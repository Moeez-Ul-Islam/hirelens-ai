import base64
import hashlib
import json
import hmac
import os
import re
import secrets
import time
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import hash_token, issue_token
from .models import (
    AccountToken, ApiToken, AuditEvent, Candidate, DirectUploadIntent,
    EvaluationRequest, InboundEmail, Job, JobMatch, Membership, Resume,
    UserSecurityProfile, Workspace,
)
from .throttles import (
    InboundThrottle, LoginThrottle, PasswordResetThrottle, RegisterThrottle,
    SensitiveActionThrottle,
)
from .serializers import (
    CandidateSerializer, EvaluationSerializer, JobMatchSerializer, JobSerializer,
    MembershipSerializer, WorkspaceSerializer,
)
from .services.parsing import extract_profile, extract_text, validate_resume_bytes
from .services.scoring import score_candidate
from .services.qstash import qstash_configured, verify_qstash_signature
from .services.storage import (
    StorageError, copy_object, create_presigned_put, delete_object,
    direct_upload_supported, get_object_bytes, head_object,
)
from .tasks import process_evaluation_request, queue_evaluation, trigger_evaluation

User = get_user_model()


def audit(workspace, actor, action_name, entity_type="", entity_id="", metadata=None):
    AuditEvent.objects.create(
        workspace=workspace, actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action_name, entity_type=entity_type, entity_id=str(entity_id),
        metadata=metadata or {},
    )


def get_workspace(request):
    """Resolve the caller's workspace, honouring X-Workspace-Id / ?workspace_id
    only when the caller is a member of it. Returns None if no membership."""
    memberships = Membership.objects.filter(user=request.user).select_related("workspace")
    requested = request.headers.get("X-Workspace-Id") or request.query_params.get("workspace_id")
    if requested:
        membership = memberships.filter(workspace_id=requested).first() if str(requested).isdigit() \
            else memberships.filter(workspace__slug=requested).first()
        if membership:
            return membership.workspace
        return None
    membership = memberships.order_by("created_at").first()
    return membership.workspace if membership else None


def require_workspace(request):
    workspace = get_workspace(request)
    if workspace is None:
        raise Http404("No workspace for this user.")
    return workspace


def get_membership(request, workspace):
    return Membership.objects.filter(user=request.user, workspace=workspace).first()


def require_owner(request, workspace):
    membership = get_membership(request, workspace)
    if not membership or membership.role != Membership.Role.OWNER:
        raise Http404("Owner access required.")
    return membership


def require_writer(request, workspace):
    membership = get_membership(request, workspace)
    if not membership or membership.role == Membership.Role.VIEWER:
        raise Http404("Write access required.")
    return membership


def no_store(response):
    response["Cache-Control"] = "private, no-store"
    return response


def rotate_inbound_secret(workspace):
    raw = secrets.token_urlsafe(48)
    workspace.inbound_secret_hash = hashlib.sha256(raw.encode()).hexdigest()
    workspace.inbound_secret_rotated_at = timezone.now()
    workspace.save(update_fields=["inbound_secret_hash", "inbound_secret_rotated_at", "updated_at"])
    return raw


def issue_account_token(user, purpose, hours):
    raw = secrets.token_urlsafe(48)
    AccountToken.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=timezone.now())
    AccountToken.objects.create(user=user, purpose=purpose, key_hash=hash_token(raw), expires_at=timezone.now() + timedelta(hours=hours))
    return raw


def send_account_email(user, subject, path, raw):
    base = getattr(settings, "FRONTEND_BASE_URL", "") or ""
    link = f"{base.rstrip('/')}{path}?token={raw}" if base else f"{path}?token={raw}"
    try:
        send_mail(subject, f"Use this link within the expiry window:\n{link}", settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
    except Exception:
        pass


def user_payload(user):
    return {
        "id": user.pk, "email": user.email, "username": user.username,
        "first_name": user.first_name, "last_name": user.last_name,
        "memberships": MembershipSerializer(user.memberships.select_related("workspace"), many=True).data,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok", "service": "hirelens-api"})


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [RegisterThrottle]

    def post(self, request):
        email = str(request.data.get("email") or "").strip().lower()[:254]
        password = str(request.data.get("password") or "")
        name = str(request.data.get("name") or "").strip()[:150]
        company = str(request.data.get("company_name") or request.data.get("workspace_name") or "").strip()[:200]
        try:
            validate_email(email)
        except ValidationError:
            return Response({"detail": "A valid email is required."}, status=400)
        if len(password) > 128:
            return Response({"detail": "Password is too long."}, status=400)
        try:
            validate_password(password)
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=400)
        if User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            return Response({"detail": "Unable to create an account with these details."}, status=400)
        first, _, last = name.partition(" ")
        try:
            with transaction.atomic():
                user = User.objects.create_user(username=email, email=email, password=password, first_name=first[:150], last_name=last[:150])
                workspace = Workspace.objects.create(name=company or f"{name or email.split('@')[0]}'s Workspace")
                Membership.objects.create(workspace=workspace, user=user, role=Membership.Role.OWNER)
                UserSecurityProfile.objects.create(user=user)
        except Exception:
            return Response({"detail": "Unable to create an account with these details."}, status=400)
        raw_verify = issue_account_token(user, AccountToken.Purpose.EMAIL_VERIFY, 48)
        send_account_email(user, "Verify your HireLens email", "/verify-email", raw_verify)
        audit(workspace, user, "workspace.created", "workspace", workspace.pk)
        return no_store(Response({"token": issue_token(user), "user": user_payload(user), "workspace": WorkspaceSerializer(workspace).data}, status=201))


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginThrottle]

    def post(self, request):
        email = str(request.data.get("email") or request.data.get("username") or "").strip().lower()[:254]
        password = str(request.data.get("password") or "")[:128]
        user = authenticate(request, username=email, password=password)
        if user is None:
            return Response({"detail": "Invalid email or password."}, status=400)
        workspace = get_workspace_for_user(user)
        return no_store(Response({"token": issue_token(user), "user": user_payload(user), "workspace": WorkspaceSerializer(workspace).data if workspace else None}))


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = getattr(request, "auth", None)
        if isinstance(token, ApiToken):
            token.revoked_at = timezone.now()
            token.save(update_fields=["revoked_at"])
        if request.data.get("all_sessions"):
            ApiToken.objects.filter(user=request.user, revoked_at__isnull=True).update(revoked_at=timezone.now())
        return Response({"detail": "Signed out."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        email = str(request.data.get("email") or "").strip().lower()[:254]
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            raw = issue_account_token(user, AccountToken.Purpose.PASSWORD_RESET, 1)
            send_account_email(user, "Reset your HireLens password", "/reset-password", raw)
        return Response({"detail": "If an account exists, a reset link has been sent."})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        raw = str(request.data.get("token") or "")
        password = str(request.data.get("password") or "")
        if len(password) > 128:
            return Response({"detail": "Password is too long."}, status=400)
        token = AccountToken.objects.select_related("user").filter(key_hash=hash_token(raw), purpose=AccountToken.Purpose.PASSWORD_RESET, used_at__isnull=True, expires_at__gt=timezone.now()).first()
        if token is None:
            return Response({"detail": "Reset link is invalid or expired."}, status=400)
        try:
            validate_password(password, user=token.user)
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=400)
        with transaction.atomic():
            token.user.set_password(password)
            token.user.save(update_fields=["password"])
            token.used_at = timezone.now()
            token.save(update_fields=["used_at"])
            ApiToken.objects.filter(user=token.user, revoked_at__isnull=True).update(revoked_at=timezone.now())
        return Response({"detail": "Password updated. Please sign in again."})


class EmailVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        raw = str(request.data.get("token") or "")
        token = AccountToken.objects.select_related("user").filter(key_hash=hash_token(raw), purpose=AccountToken.Purpose.EMAIL_VERIFY, used_at__isnull=True, expires_at__gt=timezone.now()).first()
        if token is None:
            return Response({"detail": "Verification link is invalid or expired."}, status=400)
        profile, _ = UserSecurityProfile.objects.get_or_create(user=token.user)
        profile.email_verified_at = timezone.now()
        profile.save(update_fields=["email_verified_at"])
        token.used_at = timezone.now()
        token.save(update_fields=["used_at"])
        return Response({"detail": "Email verified."})


def get_workspace_for_user(user):
    membership = Membership.objects.filter(user=user).select_related("workspace").order_by("created_at").first()
    return membership.workspace if membership else None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    workspace = get_workspace(request)
    return Response({"user": user_payload(request.user),
                     "workspace": WorkspaceSerializer(workspace).data if workspace else None})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def settings_view(request):
    workspace = require_workspace(request)
    membership = get_membership(request, workspace)
    is_owner = bool(membership and membership.role == Membership.Role.OWNER)
    rotated_secret = None
    if request.method == "POST":
        require_owner(request, workspace)
        if request.data.get("rotate_inbound_secret"):
            rotated_secret = rotate_inbound_secret(workspace)
            audit(workspace, request.user, "inbound_secret.rotated", "workspace", workspace.pk)
    payload = {
        "workspace": WorkspaceSerializer(workspace).data,
        "role": membership.role if membership else None,
        "uploads": {"direct_upload_supported": direct_upload_supported(), "max_resume_mb": settings.MAX_RESUME_SIZE_BYTES // (1024 * 1024), "supported_types": ["pdf", "docx"]},
        "limits": {"max_resume_mb": settings.MAX_RESUME_SIZE_BYTES // (1024 * 1024), "supported_types": ["pdf", "docx"]},
    }
    if is_owner:
        payload.update({
            "inbound_email_address": f"resumes+{workspace.slug}@{settings.INBOUND_EMAIL_DOMAIN}",
            "webhook_url": request.build_absolute_uri("/api/inbound/email/"),
            "email_connected": False,
            "inbound_secret_configured": bool(workspace.inbound_secret_hash),
            "inbound_email": {"address": f"resumes+{workspace.slug}@{settings.INBOUND_EMAIL_DOMAIN}", "webhook_path": "/api/inbound/email", "workspace_slug": workspace.slug, "note": "Rotate a per-workspace secret in Settings and send it as X-HireLens-Secret, or sign timestamp.raw_body with X-HireLens-Signature."},
            "evaluation": {"groq_configured": bool(settings.GROQ_API_KEY and getattr(settings, "GROQ_ENABLED", True)), "fallback": "local_fallback", "dispatch_mode": "qstash" if qstash_configured() else ("celery" if not settings.CELERY_TASK_ALWAYS_EAGER else "eager")},
        })
        if rotated_secret:
            payload["inbound_secret"] = rotated_secret
    return no_store(Response(payload))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    workspace = require_workspace(request)
    candidates = Candidate.objects.filter(workspace=workspace)
    by_status = {row["status"]: row["count"] for row in candidates.values("status").annotate(count=Count("id"))}
    return Response({
        "total_candidates": candidates.count(),
        "total_jobs": Job.objects.filter(workspace=workspace).count(),
        "jobs": Job.objects.filter(workspace=workspace).count(),
        "pipeline": by_status,
        "total_matches": JobMatch.objects.filter(workspace=workspace).count(),
        "evaluated": candidates.filter(status__in=["evaluated", "shortlisted", "interview"]).count(),
        "shortlisted": by_status.get("shortlisted", 0),
        "by_status": by_status,
        "by_source": {row["source"]: row["count"] for row in candidates.values("source").annotate(count=Count("id"))},
        "average_match_score": JobMatch.objects.filter(workspace=workspace).aggregate(avg=Avg("score"))["avg"],
        "avg_match_score": JobMatch.objects.filter(workspace=workspace).aggregate(avg=Avg("score"))["avg"],
        "recent_candidates": CandidateSerializer(candidates[:5], many=True).data,
    })


def create_candidate_with_resume(workspace, filename, data, source, name="", email="", actor=None):
    """Validate, hash, parse, persist. Returns (candidate, resume, duplicate_of)."""
    sha256 = hashlib.sha256(data).hexdigest()
    existing = Resume.objects.filter(workspace=workspace, sha256=sha256).select_related("candidate").first()
    if existing:
        return existing.candidate, existing, existing
    text, parse_status, parse_error = extract_text(filename, data)
    profile = extract_profile(text)
    candidate = Candidate.objects.create(
        workspace=workspace,
        name=name or profile.get("name_guess", ""),
        email=email or profile.get("email", ""),
        phone=profile.get("phone", ""),
        headline=profile.get("headline", ""),
        source=source,
        status=Candidate.Status.PROCESSING if parse_status == "parsed" else Candidate.Status.NEW,
    )
    from django.core.files.base import ContentFile

    resume = Resume(workspace=workspace, candidate=candidate, original_name=os.path.basename(filename or "resume"),
                    sha256=sha256, extracted_text=text, parse_status=parse_status, parse_error=parse_error)
    resume.file.save(os.path.basename(filename or "resume.pdf"), ContentFile(data), save=False)
    resume.save()
    audit(workspace, actor, "candidate.created", "candidate", candidate.pk, {"source": source})
    return candidate, resume, None


def create_candidate_with_stored_resume(workspace, filename, object_key, data, source,
                                        name="", email="", actor=None):
    """Create candidate/resume for bytes already in private object storage.

    The Resume.file field points at the existing object key; the file is not
    uploaded again through Django. Duplicate content returns the existing
    candidate so the caller can delete the redundant direct-upload object.
    """
    sha256 = hashlib.sha256(data).hexdigest()
    existing = Resume.objects.filter(workspace=workspace, sha256=sha256).select_related("candidate").first()
    if existing:
        return existing.candidate, existing, existing
    text, parse_status, parse_error = extract_text(filename, data)
    profile = extract_profile(text)
    candidate = Candidate.objects.create(
        workspace=workspace,
        name=name or profile.get("name_guess", ""),
        email=email or profile.get("email", ""),
        phone=profile.get("phone", ""),
        headline=profile.get("headline", ""),
        source=source,
        status=Candidate.Status.PROCESSING if parse_status == "parsed" else Candidate.Status.NEW,
    )
    resume = Resume(
        workspace=workspace, candidate=candidate,
        original_name=os.path.basename(filename or "resume"),
        sha256=sha256, extracted_text=text,
        parse_status=parse_status, parse_error=parse_error,
    )
    resume.file.name = object_key
    resume.save()
    audit(workspace, actor, "candidate.created", "candidate", candidate.pk,
          {"source": source, "direct_upload": True})
    return candidate, resume, None


def match_candidate_to_job(workspace, job, candidate):
    evaluation = candidate.evaluations.first()
    if evaluation is None:
        evaluation = trigger_evaluation(candidate)
    profile = evaluation.profile if evaluation else extract_profile(
        candidate.resumes.first().extracted_text if candidate.resumes.first() else "")
    result = score_candidate(job, profile)
    match, _ = JobMatch.objects.update_or_create(
        job=job, candidate=candidate,
        defaults={
            "workspace": workspace, "evaluation": evaluation,
            "score": result["score"], "breakdown": result["breakdown"],
            "matched_skills": result["matched_skills"],
            "partial_skills": result["partial_skills"],
            "missing_skills": result["missing_skills"],
            "key_qualities": evaluation.key_qualities if evaluation else [],
        },
    )
    return match


class CandidateViewSet(viewsets.ModelViewSet):
    serializer_class = CandidateSerializer
    throttle_classes = [SensitiveActionThrottle]

    def get_queryset(self):
        workspace = require_workspace(self.request)
        qs = Candidate.objects.filter(workspace=workspace).prefetch_related("resumes", "evaluations", "job_matches")
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("source"):
            qs = qs.filter(source=params["source"])
        search = params.get("search") or params.get("q")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(email__icontains=search) | Q(headline__icontains=search))
        ordering = params.get("ordering", "-created_at")
        if ordering in ("-created_at", "created_at", "name", "-name", "status", "-status"):
            qs = qs.order_by(ordering)
        return qs

    def perform_create(self, serializer):
        workspace = require_workspace(self.request)
        require_writer(self.request, workspace)
        candidate = serializer.save(workspace=workspace)
        audit(workspace, self.request.user, "candidate.created", "candidate", candidate.pk, {"source": "manual"})

    def perform_update(self, serializer):
        workspace = require_workspace(self.request)
        require_writer(self.request, workspace)
        serializer.save()

    def perform_destroy(self, instance):
        workspace = require_workspace(self.request)
        require_owner(self.request, workspace)
        candidate_id = instance.pk
        for resume in list(instance.resumes.all()):
            if resume.file:
                try:
                    resume.file.delete(save=False)
                except Exception:
                    pass
        instance.delete()
        audit(workspace, self.request.user, "candidate.deleted", "candidate", candidate_id)

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        workspace = require_workspace(request)
        require_writer(request, workspace)
        uploaded = request.FILES.get("file") or request.FILES.get("resume")
        if uploaded is None:
            return Response({"detail": "A resume file is required (field: file)."}, status=400)
        data = uploaded.read()
        error = validate_resume_bytes(uploaded.name, data, settings.MAX_RESUME_SIZE_BYTES)
        if error:
            return Response({"detail": error}, status=400)
        candidate, resume, duplicate = create_candidate_with_resume(
            workspace, uploaded.name, data, Candidate.Source.UPLOAD,
            name=request.data.get("name", ""), email=request.data.get("email", ""), actor=request.user,
        )
        if duplicate:
            return Response({"duplicate": True, "candidate": CandidateSerializer(candidate).data}, status=200)
        evaluation, evaluation_request, queued = queue_evaluation(candidate)
        candidate.refresh_from_db()
        payload = {"duplicate": False, "candidate": CandidateSerializer(candidate).data,
                   "evaluation": EvaluationSerializer(evaluation).data if evaluation else None,
                   "queued": queued,
                   "evaluation_request_id": evaluation_request.pk}
        job_id = request.data.get("job_id")
        if job_id:
            job = get_object_or_404(Job, pk=job_id, workspace=workspace)
            payload["match"] = JobMatchSerializer(match_candidate_to_job(workspace, job, candidate)).data
        return Response(payload, status=201)


    @action(detail=False, methods=["post"], url_path="upload/presign")
    def upload_presign(self, request):
        """Issue a short-lived direct PUT URL for private R2/S3 storage.

        Returns direct_upload=false instead of an error when object storage
        is not configured, so the frontend can fall back to multipart upload
        on local/small deployments.
        """
        workspace = require_workspace(request)
        filename = os.path.basename((request.data.get("filename") or "").strip())
        content_type = (request.data.get("content_type") or "").strip().lower()
        try:
            size_bytes = int(request.data.get("size_bytes") or request.data.get("size") or 0)
        except (TypeError, ValueError):
            size_bytes = 0
        expected_sha256 = (request.data.get("sha256") or "").strip().lower()
        allowed = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }
        ext = os.path.splitext(filename)[1].lower()
        if ext not in allowed:
            return Response({"detail": "Only PDF and DOCX resumes are supported."}, status=400)
        if content_type and content_type != allowed[ext]:
            return Response({"detail": "Content type does not match the resume file type."}, status=400)
        content_type = allowed[ext]
        if size_bytes <= 0:
            return Response({"detail": "File is empty."}, status=400)
        if size_bytes > settings.MAX_RESUME_SIZE_BYTES:
            return Response({"detail": "File exceeds the resume size limit."}, status=400)
        if expected_sha256 and not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
            return Response({"detail": "Invalid SHA-256 hash."}, status=400)
        if not direct_upload_supported():
            return Response({
                "direct_upload": False,
                "reason": "Private object storage is not configured; use multipart upload.",
            })
        object_key = f"workspaces/{workspace.pk}/resumes/direct/{uuid.uuid4().hex}{ext}"
        expires_in = min(300, int(getattr(settings, "DIRECT_UPLOAD_URL_EXPIRY_SECONDS", 180)))
        intent = DirectUploadIntent.objects.create(
            workspace=workspace, user=request.user, object_key=object_key,
            original_name=filename, content_type=content_type,
            size_bytes=size_bytes, sha256=expected_sha256,
            expires_at=timezone.now() + timedelta(seconds=expires_in),
        )
        try:
            # Do not sign custom metadata headers here: the browser would
            # have to echo them exactly and R2 CORS would need to allow
            # them. Workspace/user binding lives in DirectUploadIntent.
            upload_url = create_presigned_put(
                object_key, content_type, expires_in=expires_in, content_length=size_bytes,
            )
        except StorageError as exc:
            intent.status = DirectUploadIntent.Status.FAILED
            intent.error = str(exc)
            intent.save(update_fields=["status", "error", "updated_at"])
            return Response({
                "direct_upload": False,
                "reason": "Direct upload is unavailable; use multipart upload.",
            })
        audit(workspace, request.user, "resume.direct_upload_issued", "direct_upload", intent.pk)
        return Response({
            "direct_upload": True,
            "upload_id": intent.pk,
            "object_key": object_key,
            "upload_url": upload_url,
            "method": "PUT",
            "headers": {"Content-Type": content_type, "Content-Length": str(size_bytes)},
            "expires_in": expires_in,
        })

    @action(detail=False, methods=["post"], url_path="upload/complete")
    def upload_complete(self, request):
        """Validate a direct-uploaded object and create/queue the candidate."""
        workspace = require_workspace(request)
        upload_id = request.data.get("upload_id")
        object_key = (request.data.get("object_key") or "").strip()
        with transaction.atomic():
            intent = (
                DirectUploadIntent.objects.select_for_update(of=("self",))
                .filter(pk=upload_id, workspace=workspace, user=request.user)
                .first()
            )
            if intent is None:
                return Response({"detail": "Upload intent not found."}, status=404)
            if intent.object_key != object_key:
                return Response({"detail": "Object key does not match this upload."}, status=400)
            if intent.status == DirectUploadIntent.Status.COMPLETED and intent.candidate_id:
                candidate = intent.candidate
                return Response({
                    "duplicate": True, "queued": candidate.status == Candidate.Status.PROCESSING,
                    "candidate": CandidateSerializer(candidate).data,
                    "evaluation": EvaluationSerializer(candidate.evaluations.first()).data
                    if candidate.evaluations.first() else None,
                })
            if intent.status != DirectUploadIntent.Status.PENDING:
                return Response({"detail": "This upload can no longer be completed."}, status=400)
            if intent.expires_at < timezone.now():
                intent.status = DirectUploadIntent.Status.EXPIRED
                intent.save(update_fields=["status", "updated_at"])
                return Response({"detail": "This upload URL has expired. Please upload again."}, status=400)
            # Claim completion before reading the object so concurrent or
            # repeated completion calls cannot create two candidates. A
            # validation failure below marks the intent failed.
            intent.status = DirectUploadIntent.Status.COMPLETED
            intent.completed_at = timezone.now()
            intent.save(update_fields=["status", "completed_at", "updated_at"])

        try:
            head = head_object(object_key)
            actual_size = int(head.get("ContentLength") or 0)
            actual_type = (head.get("ContentType") or "").lower()
            if actual_size != intent.size_bytes:
                raise StorageError("Uploaded file size does not match the upload request.")
            if actual_type and actual_type != intent.content_type:
                raise StorageError("Uploaded file type does not match the upload request.")
            data = get_object_bytes(object_key, settings.MAX_RESUME_SIZE_BYTES)
        except StorageError as exc:
            delete_object(object_key)
            intent.status = DirectUploadIntent.Status.FAILED
            intent.error = str(exc)
            intent.save(update_fields=["status", "error", "updated_at"])
            return Response({"detail": str(exc)}, status=400)

        error = validate_resume_bytes(intent.original_name, data, settings.MAX_RESUME_SIZE_BYTES)
        actual_sha256 = hashlib.sha256(data).hexdigest()
        if not error and intent.sha256 and not hmac.compare_digest(actual_sha256, intent.sha256):
            error = "Uploaded file hash does not match the upload request."
        if error:
            delete_object(object_key)
            intent.status = DirectUploadIntent.Status.FAILED
            intent.error = error
            intent.save(update_fields=["status", "error", "updated_at"])
            return Response({"detail": error}, status=400)

        final_key = f"workspaces/{workspace.pk}/resumes/final/{uuid.uuid4().hex}{os.path.splitext(intent.original_name)[1].lower()}"
        try:
            copy_object(object_key, final_key, intent.content_type)
        except StorageError as exc:
            delete_object(object_key)
            intent.status = DirectUploadIntent.Status.FAILED
            intent.error = str(exc)
            intent.save(update_fields=["status", "error", "updated_at"])
            return Response({"detail": "Could not finalize upload. Please try again."}, status=400)
        delete_object(object_key)
        candidate, resume, duplicate = create_candidate_with_stored_resume(
            workspace, intent.original_name, final_key, data,
            Candidate.Source.UPLOAD,
            name=request.data.get("name", ""), email=request.data.get("email", ""),
            actor=request.user,
        )
        intent.candidate = candidate
        intent.save(update_fields=["candidate", "updated_at"])
        if duplicate:
            # The existing resume already has its own stored object.
            delete_object(final_key)
            return Response({
                "duplicate": True, "queued": False,
                "candidate": CandidateSerializer(candidate).data,
                "evaluation": EvaluationSerializer(candidate.evaluations.first()).data
                if candidate.evaluations.first() else None,
            })
        evaluation, evaluation_request, queued = queue_evaluation(candidate)
        candidate.refresh_from_db()
        payload = {
            "duplicate": False, "queued": queued,
            "evaluation_request_id": evaluation_request.pk,
            "candidate": CandidateSerializer(candidate).data,
            "evaluation": EvaluationSerializer(evaluation).data if evaluation else None,
        }
        job_id = request.data.get("job_id")
        if job_id:
            job = get_object_or_404(Job, pk=job_id, workspace=workspace)
            payload["match"] = JobMatchSerializer(match_candidate_to_job(workspace, job, candidate)).data
        return Response(payload, status=201)

    @action(detail=True, methods=["post"])
    def evaluate(self, request, pk=None):
        workspace = require_workspace(request)
        require_writer(request, workspace)
        candidate = get_object_or_404(Candidate, pk=pk, workspace=workspace)
        evaluation, evaluation_request, queued = queue_evaluation(candidate)
        candidate.refresh_from_db()
        return Response({"candidate": CandidateSerializer(candidate).data,
                         "evaluation": EvaluationSerializer(evaluation).data if evaluation else None,
                         "queued": queued,
                         "evaluation_request_id": evaluation_request.pk})

    @action(detail=True, methods=["get"], url_path="resume/download")
    def resume_download(self, request, pk=None):
        workspace = require_workspace(request)
        candidate = get_object_or_404(Candidate, pk=pk, workspace=workspace)
        resume = candidate.resumes.exclude(file="").exclude(file__isnull=True).first()
        if resume is None or not resume.file:
            raise Http404("No resume file for this candidate.")
        try:
            with resume.file.open("rb") as stream:
                data = stream.read(settings.MAX_RESUME_SIZE_BYTES + 1)
        except Exception:
            raise Http404("Resume file is unavailable.")
        if len(data) > settings.MAX_RESUME_SIZE_BYTES or (resume.sha256 and not hmac.compare_digest(hashlib.sha256(data).hexdigest(), resume.sha256)):
            audit(workspace, request.user, "resume.integrity_failed", "candidate", candidate.pk)
            return Response({"detail": "Resume integrity check failed."}, status=409)
        audit(workspace, request.user, "resume.downloaded", "candidate", candidate.pk)
        response = HttpResponse(data, content_type="application/octet-stream")
        safe_name = os.path.basename(resume.original_name or "resume").replace('"', "")
        response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
        return no_store(response)


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    throttle_classes = [SensitiveActionThrottle]

    def get_queryset(self):
        workspace = require_workspace(self.request)
        qs = Job.objects.filter(workspace=workspace)
        search = self.request.query_params.get("search") or self.request.query_params.get("q")
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(description__icontains=search))
        return qs

    def perform_create(self, serializer):
        workspace = require_workspace(self.request)
        require_writer(self.request, workspace)
        job = serializer.save(workspace=workspace)
        audit(workspace, self.request.user, "job.created", "job", job.pk)

    def perform_update(self, serializer):
        require_writer(self.request, require_workspace(self.request))
        serializer.save()

    def perform_destroy(self, instance):
        workspace = require_workspace(self.request)
        require_owner(self.request, workspace)
        job_id = instance.pk
        instance.delete()
        audit(workspace, self.request.user, "job.deleted", "job", job_id)

    @action(detail=True, methods=["get"])
    def matches(self, request, pk=None):
        workspace = require_workspace(request)
        job = get_object_or_404(Job, pk=pk, workspace=workspace)
        matches = job.matches.select_related("candidate")[:200]
        return no_store(Response(JobMatchSerializer(matches, many=True).data))

    @action(detail=True, methods=["post"], url_path=r"match/(?P<candidate_id>[0-9]+)")
    def match(self, request, pk=None, candidate_id=None):
        workspace = require_workspace(request)
        require_writer(request, workspace)
        job = get_object_or_404(Job, pk=pk, workspace=workspace)
        candidate = get_object_or_404(Candidate, pk=candidate_id, workspace=workspace)
        match = match_candidate_to_job(workspace, job, candidate)
        audit(workspace, request.user, "job.matched", "job", job.pk,
              {"candidate_id": candidate.pk, "score": match.score})
        return Response(JobMatchSerializer(match).data)


class InboundEmailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [InboundThrottle]

    def post(self, request):
        data = request.data
        workspace = None
        if data.get("workspace_id"):
            workspace = Workspace.objects.filter(pk=data["workspace_id"]).first()
        elif data.get("workspace_slug"):
            workspace = Workspace.objects.filter(slug=data["workspace_slug"]).first()
        if workspace is None or not workspace.inbound_secret_hash:
            return Response({"detail": "Invalid inbound credentials."}, status=401)
        provided = request.headers.get("X-HireLens-Secret", "")
        secret_ok = bool(provided) and hmac.compare_digest(hashlib.sha256(provided.encode()).hexdigest(), workspace.inbound_secret_hash)
        signature = request.headers.get("X-HireLens-Signature", "")
        timestamp = request.headers.get("X-HireLens-Timestamp", "")
        signature_ok = False
        if signature and timestamp and provided:
            try:
                ts = int(timestamp)
            except ValueError:
                ts = 0
            if abs(int(time.time()) - ts) <= 300:
                expected = hmac.new(provided.encode(), f"{timestamp}.".encode() + (request.body or b""), hashlib.sha256).hexdigest()
                signature_ok = hmac.compare_digest(expected, signature.removeprefix("sha256="))
        if not secret_ok or (signature and not signature_ok):
            return Response({"detail": "Invalid inbound credentials."}, status=401)
        message_id = (data.get("message_id") or "").strip()
        if not message_id:
            return Response({"detail": "message_id is required."}, status=400)

        existing = InboundEmail.objects.filter(workspace=workspace, message_id=message_id).first()
        if existing:
            return Response({"duplicate": True, "inbound_email_id": existing.pk,
                             "candidate_id": existing.candidate_id}, status=200)

        body_text = str(data.get("body_text") or "")[:200000]
        attachments = data.get("attachments") or []
        if not isinstance(attachments, list) or len(attachments) > int(getattr(settings, "MAX_INBOUND_ATTACHMENTS", 5)):
            return Response({"detail": "Too many attachments."}, status=400)
        inbound = InboundEmail.objects.create(
            workspace=workspace, message_id=message_id[:500],
            sender=str(data.get("from_email") or "")[:254],
            subject=str(data.get("subject") or "")[:500],
            body_text=body_text,
        )
        candidate = None
        try:
            total_bytes = 0
            for attachment in attachments:
                if not isinstance(attachment, dict):
                    continue
                filename = os.path.basename(str(attachment.get("filename") or "resume.pdf"))[:300]
                encoded = str(attachment.get("content_base64") or "")
                if len(encoded) > (settings.MAX_RESUME_SIZE_BYTES * 4 // 3 + 1024):
                    continue
                try:
                    raw = base64.b64decode(encoded, validate=True)
                except Exception:
                    continue
                total_bytes += len(raw)
                if total_bytes > int(getattr(settings, "MAX_INBOUND_TOTAL_BYTES", 20*1024*1024)):
                    break
                if validate_resume_bytes(filename, raw, settings.MAX_RESUME_SIZE_BYTES):
                    continue
                cand, resume, duplicate = create_candidate_with_resume(
                    workspace, filename, raw, Candidate.Source.EMAIL,
                    email=data.get("from_email") or "",
                )
                if duplicate:
                    inbound.status = InboundEmail.Status.DUPLICATE
                    inbound.candidate = cand
                    inbound.save(update_fields=["status", "candidate"])
                    return Response({"duplicate": True, "reason": "file_hash",
                                     "candidate_id": cand.pk}, status=200)
                if candidate is None:
                    candidate = cand
                else:
                    # Extra attachments attach to the first candidate.
                    resume.candidate = candidate
                    resume.save(update_fields=["candidate"])
                    cand.delete()
            if candidate is None:
                # No usable attachment: candidate from the email body itself.
                profile = extract_profile(inbound.body_text)
                candidate = Candidate.objects.create(
                    workspace=workspace, name=profile.get("name_guess", ""),
                    email=data.get("from_email") or profile.get("email", ""),
                    phone=profile.get("phone", ""), headline=(data.get("subject") or "")[:300],
                    source=Candidate.Source.EMAIL,
                )
                Resume.objects.create(
                    workspace=workspace, candidate=candidate, original_name="email-body.txt",
                    sha256=hashlib.sha256(inbound.body_text.encode()).hexdigest(),
                    extracted_text=inbound.body_text,
                    parse_status=Resume.ParseStatus.PARSED if len(inbound.body_text) >= 50 else Resume.ParseStatus.NEEDS_OCR,
                )
            evaluation, evaluation_request, queued = queue_evaluation(candidate)
            inbound.status = InboundEmail.Status.PROCESSED
            inbound.candidate = candidate
            inbound.save(update_fields=["status", "candidate"])
            audit(workspace, None, "inbound_email.processed", "candidate", candidate.pk,
                  {"message_id": message_id})
            candidate.refresh_from_db()
            return Response({
                "duplicate": False, "inbound_email_id": inbound.pk,
                "candidate": CandidateSerializer(candidate).data,
                "evaluation": EvaluationSerializer(evaluation).data if evaluation else None,
                "queued": queued,
                "evaluation_request_id": evaluation_request.pk,
            }, status=201)
        except Exception as exc:
            inbound.status = InboundEmail.Status.FAILED
            inbound.error = f"{type(exc).__name__}: {exc}"
            inbound.save(update_fields=["status", "error"])
            return Response({"detail": "Failed to process inbound email."}, status=500)


class QStashEvaluationView(APIView):
    throttle_classes = [InboundThrottle]
    """Protected QStash callback. Signature verification uses raw body."""

    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = []

    def post(self, request):
        raw_body = request.body or b""
        expected_url = getattr(settings, "QSTASH_CALLBACK_URL", "") or ""
        if not verify_qstash_signature(
            request.headers.get("Upstash-Signature", ""), raw_body, expected_url
        ):
            return Response({"detail": "Invalid QStash signature."}, status=401)
        try:
            payload = json.loads(raw_body.decode() or "{}")
        except Exception:
            return Response({"detail": "Invalid JSON body."}, status=400)
        req = EvaluationRequest.objects.filter(
            pk=payload.get("evaluation_request_id"),
            idempotency_key=payload.get("idempotency_key"),
            candidate_id=payload.get("candidate_id"),
            workspace_id=payload.get("workspace_id"),
        ).first()
        if req is None:
            return Response({"detail": "Evaluation request not found."}, status=404)
        try:
            evaluation, duplicate = process_evaluation_request(req.pk)
        except Exception:
            # 500 asks QStash to retry; the request row makes retry safe.
            return Response({"detail": "Evaluation failed; retry requested."}, status=500)
        return Response({
            "ok": True,
            "duplicate": duplicate,
            "evaluation_request_id": req.pk,
            "evaluation_id": evaluation.pk if evaluation else None,
            "status": "completed" if evaluation else "processing",
        })

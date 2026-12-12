import base64
import hashlib
import hmac
import os

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditEvent, Candidate, InboundEmail, Job, JobMatch, Membership, Resume, Workspace
from .serializers import (
    CandidateSerializer, EvaluationSerializer, JobMatchSerializer, JobSerializer,
    MembershipSerializer, WorkspaceSerializer,
)
from .services.parsing import extract_profile, extract_text, validate_resume_bytes
from .services.scoring import score_candidate
from .tasks import trigger_evaluation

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

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        name = (request.data.get("name") or "").strip()
        company = (request.data.get("company_name") or request.data.get("workspace_name") or "").strip()
        if not email or "@" not in email:
            return Response({"detail": "A valid email is required."}, status=400)
        if len(password) < 8:
            return Response({"detail": "Password must be at least 8 characters."}, status=400)
        if User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            return Response({"detail": "An account with this email already exists."}, status=400)
        first, _, last = name.partition(" ")
        user = User.objects.create_user(username=email, email=email, password=password,
                                        first_name=first, last_name=last)
        workspace = Workspace.objects.create(name=company or f"{name or email.split('@')[0]}'s Workspace")
        Membership.objects.create(workspace=workspace, user=user, role=Membership.Role.OWNER)
        token, _ = Token.objects.get_or_create(user=user)
        audit(workspace, user, "workspace.created", "workspace", workspace.pk)
        return Response({"token": token.key, "user": user_payload(user),
                         "workspace": WorkspaceSerializer(workspace).data}, status=201)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or request.data.get("username") or "").strip().lower()
        password = request.data.get("password") or ""
        user = authenticate(request, username=email, password=password)
        if user is None:
            return Response({"detail": "Invalid email or password."}, status=400)
        token, _ = Token.objects.get_or_create(user=user)
        workspace = get_workspace_for_user(user)
        return Response({"token": token.key, "user": user_payload(user),
                         "workspace": WorkspaceSerializer(workspace).data if workspace else None})


def get_workspace_for_user(user):
    membership = Membership.objects.filter(user=user).select_related("workspace").order_by("created_at").first()
    return membership.workspace if membership else None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    workspace = get_workspace(request)
    return Response({"user": user_payload(request.user),
                     "workspace": WorkspaceSerializer(workspace).data if workspace else None})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def settings_view(request):
    workspace = require_workspace(request)
    membership = Membership.objects.filter(user=request.user, workspace=workspace).first()
    return Response({
        "workspace": WorkspaceSerializer(workspace).data,
        "role": membership.role if membership else None,
        "inbound_email_address": f"resumes+{workspace.slug}@{settings.INBOUND_EMAIL_DOMAIN}",
        "webhook_url": request.build_absolute_uri("/api/inbound/email/"),
        "email_connected": False,
        "inbound_email": {
            "address": f"resumes+{workspace.slug}@{settings.INBOUND_EMAIL_DOMAIN}",
            "webhook_path": "/api/inbound/email",
            "workspace_slug": workspace.slug,
            "note": "Placeholder address. Point your inbound email provider webhook at the webhook path with the shared-secret header.",
        },
        "evaluation": {"groq_configured": bool(settings.GROQ_API_KEY),
                       "fallback": "local_fallback"},
        "limits": {"max_resume_mb": settings.MAX_RESUME_SIZE_BYTES // (1024 * 1024),
                   "supported_types": ["pdf", "docx"]},
    })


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
        candidate = serializer.save(workspace=workspace)
        audit(workspace, self.request.user, "candidate.created", "candidate", candidate.pk, {"source": "manual"})

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        workspace = require_workspace(request)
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
        evaluation = trigger_evaluation(candidate)
        candidate.refresh_from_db()
        payload = {"duplicate": False, "candidate": CandidateSerializer(candidate).data,
                   "evaluation": EvaluationSerializer(evaluation).data if evaluation else None}
        job_id = request.data.get("job_id")
        if job_id:
            job = get_object_or_404(Job, pk=job_id, workspace=workspace)
            payload["match"] = JobMatchSerializer(match_candidate_to_job(workspace, job, candidate)).data
        return Response(payload, status=201)

    @action(detail=True, methods=["post"])
    def evaluate(self, request, pk=None):
        workspace = require_workspace(request)
        candidate = get_object_or_404(Candidate, pk=pk, workspace=workspace)
        evaluation = trigger_evaluation(candidate)
        candidate.refresh_from_db()
        return Response({"candidate": CandidateSerializer(candidate).data,
                         "evaluation": EvaluationSerializer(evaluation).data if evaluation else None,
                         "queued": evaluation is None})

    @action(detail=True, methods=["get"], url_path="resume/download")
    def resume_download(self, request, pk=None):
        workspace = require_workspace(request)
        candidate = get_object_or_404(Candidate, pk=pk, workspace=workspace)
        resume = candidate.resumes.exclude(file="").exclude(file__isnull=True).first()
        if resume is None or not resume.file:
            raise Http404("No resume file for this candidate.")
        audit(workspace, request.user, "resume.downloaded", "candidate", candidate.pk)
        return FileResponse(resume.file.open("rb"), as_attachment=True,
                            filename=resume.original_name or "resume")


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer

    def get_queryset(self):
        workspace = require_workspace(self.request)
        qs = Job.objects.filter(workspace=workspace)
        search = self.request.query_params.get("search") or self.request.query_params.get("q")
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(description__icontains=search))
        return qs

    def perform_create(self, serializer):
        workspace = require_workspace(self.request)
        job = serializer.save(workspace=workspace)
        audit(workspace, self.request.user, "job.created", "job", job.pk)

    @action(detail=True, methods=["get"])
    def matches(self, request, pk=None):
        workspace = require_workspace(request)
        job = get_object_or_404(Job, pk=pk, workspace=workspace)
        return Response(JobMatchSerializer(job.matches.select_related("candidate"), many=True).data)

    @action(detail=True, methods=["post"], url_path=r"match/(?P<candidate_id>[0-9]+)")
    def match(self, request, pk=None, candidate_id=None):
        workspace = require_workspace(request)
        job = get_object_or_404(Job, pk=pk, workspace=workspace)
        candidate = get_object_or_404(Candidate, pk=candidate_id, workspace=workspace)
        match = match_candidate_to_job(workspace, job, candidate)
        audit(workspace, request.user, "job.matched", "job", job.pk,
              {"candidate_id": candidate.pk, "score": match.score})
        return Response(JobMatchSerializer(match).data)


class InboundEmailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        secret = settings.INBOUND_EMAIL_SECRET
        provided = request.headers.get("X-HireLens-Secret", "")
        if not secret:
            return Response({"detail": "Inbound email is not configured."}, status=503)
        if not hmac.compare_digest(provided, secret):
            return Response({"detail": "Invalid shared secret."}, status=401)

        data = request.data
        workspace = None
        if data.get("workspace_id"):
            workspace = Workspace.objects.filter(pk=data["workspace_id"]).first()
        elif data.get("workspace_slug"):
            workspace = Workspace.objects.filter(slug=data["workspace_slug"]).first()
        if workspace is None:
            return Response({"detail": "Workspace not found."}, status=404)
        message_id = (data.get("message_id") or "").strip()
        if not message_id:
            return Response({"detail": "message_id is required."}, status=400)

        existing = InboundEmail.objects.filter(workspace=workspace, message_id=message_id).first()
        if existing:
            return Response({"duplicate": True, "inbound_email_id": existing.pk,
                             "candidate_id": existing.candidate_id}, status=200)

        inbound = InboundEmail.objects.create(
            workspace=workspace, message_id=message_id,
            sender=(data.get("from_email") or "")[:254],
            subject=(data.get("subject") or "")[:500],
            body_text=data.get("body_text") or "",
        )
        attachments = data.get("attachments") or []
        candidate = None
        try:
            for attachment in attachments:
                filename = attachment.get("filename") or "resume.pdf"
                try:
                    raw = base64.b64decode(attachment.get("content_base64") or "", validate=True)
                except Exception:
                    continue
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
            evaluation = trigger_evaluation(candidate)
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
            }, status=201)
        except Exception as exc:
            inbound.status = InboundEmail.Status.FAILED
            inbound.error = f"{type(exc).__name__}: {exc}"
            inbound.save(update_fields=["status", "error"])
            return Response({"detail": "Failed to process inbound email."}, status=500)

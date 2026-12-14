import hashlib
import logging

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import AuditEvent, Candidate, Evaluation, EvaluationRequest
from .services.qstash import QStashError, publish_evaluation, qstash_configured
from .services.evaluation import evaluate_text

logger = logging.getLogger(__name__)


def evaluation_cache_key(resume, text):
    """Cache identity: resume content + model + prompt version."""
    resume_hash = (resume.sha256 if resume and resume.sha256
                   else hashlib.sha256((text or "").encode()).hexdigest())
    raw = f"{resume_hash}|{settings.GROQ_MODEL}|{settings.GROQ_PROMPT_VERSION}"
    return hashlib.sha256(raw.encode()).hexdigest()


def workspace_budget_block_reason(workspace):
    """Return a reason string when today's Groq budget is exhausted."""
    if not getattr(settings, "GROQ_ENABLED", True):
        return "AI evaluation is disabled by the global kill switch; used local fallback."
    today = timezone.localdate()
    global_today = Evaluation.objects.filter(method=Evaluation.Method.GROQ, created_at__date=today).exclude(usage__cached=True)
    global_eval_limit = int(getattr(settings, "GLOBAL_DAILY_EVAL_LIMIT", 0) or 0)
    if global_eval_limit and global_today.count() >= global_eval_limit:
        return "Global daily AI evaluation limit reached; used local fallback."
    global_token_limit = int(getattr(settings, "GLOBAL_DAILY_TOKEN_LIMIT", 0) or 0)
    if global_token_limit:
        global_used = sum((e.usage or {}).get("total_tokens", 0) for e in global_today.only("usage"))
        if global_used >= global_token_limit:
            return "Global daily AI token budget reached; used local fallback."
    global_cost_limit = float(getattr(settings, "GLOBAL_DAILY_COST_LIMIT_USD", 0) or 0)
    if global_cost_limit:
        global_spent = global_today.aggregate(total=Sum("estimated_cost_usd"))["total"] or 0
        if global_spent >= global_cost_limit:
            return "Global daily AI cost budget reached; used local fallback."
    todays = Evaluation.objects.filter(
        workspace=workspace, method=Evaluation.Method.GROQ,
        created_at__date=today).exclude(usage__cached=True)
    eval_limit = int(getattr(settings, "WORKSPACE_DAILY_EVAL_LIMIT", 0) or 0)
    if eval_limit and todays.count() >= eval_limit:
        return (f"Daily workspace AI evaluation limit ({eval_limit}) reached; "
                "used local fallback.")
    token_limit = int(getattr(settings, "WORKSPACE_DAILY_TOKEN_LIMIT", 0) or 0)
    if token_limit:
        used = sum((e.usage or {}).get("total_tokens", 0) for e in todays.only("usage"))
        if used >= token_limit:
            return (f"Daily workspace AI token budget ({token_limit}) reached; "
                    "used local fallback.")
    cost_limit = float(getattr(settings, "WORKSPACE_DAILY_COST_LIMIT_USD", 0) or 0)
    if cost_limit:
        spent = todays.aggregate(total=Sum("estimated_cost_usd"))["total"] or 0
        if spent >= cost_limit:
            return (f"Daily workspace AI cost budget (${cost_limit}) reached; "
                    "used local fallback.")
    return ""


def run_evaluation(candidate_id):
    """Synchronous evaluation core used by the Celery task and eager mode.

    Cost controls, in order: evaluation cache (same resume + model + prompt
    version in this workspace reuses the prior Groq result at zero API
    cost), then per-workspace daily budgets (exhausted = local fallback).
    """
    candidate = Candidate.objects.select_related("workspace").get(pk=candidate_id)
    resume = candidate.resumes.first()
    text = resume.extracted_text if resume else ""
    parse_status = resume.parse_status if resume else "failed"
    cache_key = evaluation_cache_key(resume, text)
    cache_hit = False
    result = error = None
    if getattr(settings, "GROQ_API_KEY", ""):
        cached = (Evaluation.objects.filter(
            workspace=candidate.workspace, method=Evaluation.Method.GROQ,
            cache_key=cache_key).order_by("-created_at").first())
        if cached is not None:
            cache_hit = True
            result = {
                "profile": cached.profile,
                "key_qualities": cached.key_qualities,
                "strengths": cached.strengths,
                "gaps": cached.gaps,
                "risks": cached.risks,
                "interview_questions": cached.interview_questions,
                "method": "groq",
                "model_name": cached.model_name,
                "prompt_version": cached.prompt_version,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0,
                          "total_tokens": 0, "cached": True,
                          "cached_from_evaluation_id": cached.pk},
                "estimated_cost_usd": 0.0,
                "evidence_verification": cached.evidence_verification,
            }
            error = "Evaluation cache hit; reused prior Groq result at zero API cost."
    if result is None:
        blocked = workspace_budget_block_reason(candidate.workspace) \
            if getattr(settings, "GROQ_API_KEY", "") else ""
        result, error = evaluate_text(
            text, parse_status, allow_groq=not blocked,
            groq_blocked_reason=blocked)
    evaluation = Evaluation.objects.create(
        workspace=candidate.workspace,
        candidate=candidate,
        resume=resume,
        profile=result["profile"],
        key_qualities=result["key_qualities"],
        strengths=result["strengths"],
        gaps=result["gaps"],
        risks=result["risks"],
        interview_questions=result["interview_questions"],
        method=result["method"],
        model_name=result["model_name"],
        cache_key=cache_key if result["method"] == "groq" else "",
        prompt_version=result.get("prompt_version", ""),
        usage=result.get("usage", {}),
        estimated_cost_usd=result.get("estimated_cost_usd", 0.0),
        evidence_verification=result.get("evidence_verification", {}),
        error=error,
    )
    logger.info(
        "Evaluation candidate=%s workspace=%s method=%s cache_hit=%s "
        "total_tokens=%s estimated_cost_usd=%s",
        candidate.pk, candidate.workspace_id, result["method"], cache_hit,
        (result.get("usage") or {}).get("total_tokens", 0),
        result.get("estimated_cost_usd", 0.0))
    profile = result["profile"]
    updates = {}
    if not candidate.email and profile.get("email"):
        updates["email"] = profile["email"]
    if not candidate.phone and profile.get("phone"):
        updates["phone"] = profile["phone"]
    if not candidate.name and profile.get("name_guess"):
        updates["name"] = profile["name_guess"]
    if not candidate.headline and profile.get("headline"):
        updates["headline"] = profile["headline"]
    if candidate.status in (Candidate.Status.NEW, Candidate.Status.PROCESSING):
        updates["status"] = Candidate.Status.EVALUATED
    if updates:
        for field, value in updates.items():
            setattr(candidate, field, value)
        candidate.save(update_fields=list(updates.keys()) + ["updated_at"])
    AuditEvent.objects.create(
        workspace=candidate.workspace, action="candidate.evaluated",
        entity_type="candidate", entity_id=str(candidate.pk),
        metadata={"method": result["method"], "evaluation_id": evaluation.pk,
                  "cache_hit": cache_hit,
                  "usage": result.get("usage", {}),
                  "estimated_cost_usd": result.get("estimated_cost_usd", 0.0),
                  "evidence_verification": result.get("evidence_verification", {})},
    )
    return evaluation


def process_evaluation_request(request_id):
    """Claim and run one evaluation request idempotently.

    Returns (evaluation_or_none, duplicate_bool). Completed requests return
    their existing evaluation. A fresh running request is treated as an
    in-progress duplicate; a stale running request can be reclaimed after a
    crashed callback. Failed requests can be retried by QStash/Celery.
    """
    stale_before = timezone.now() - timezone.timedelta(
        seconds=int(getattr(settings, "EVALUATION_REQUEST_STALE_SECONDS", 900))
    )
    with transaction.atomic():
        req = (
            EvaluationRequest.objects.select_for_update(of=("self",))
            .select_related("candidate", "workspace", "evaluation")
            .get(pk=request_id)
        )
        if req.status == EvaluationRequest.Status.COMPLETED:
            return req.evaluation, True
        if (
            req.status == EvaluationRequest.Status.RUNNING
            and req.started_at
            and req.started_at > stale_before
        ):
            return None, True
        req.status = EvaluationRequest.Status.RUNNING
        req.attempts += 1
        req.started_at = timezone.now()
        req.last_error = ""
        req.save(update_fields=["status", "attempts", "started_at", "last_error", "updated_at"])
        candidate_id = req.candidate_id
    try:
        evaluation = run_evaluation(candidate_id)
    except Exception as exc:
        EvaluationRequest.objects.filter(pk=request_id).update(
            status=EvaluationRequest.Status.FAILED,
            last_error=f"{type(exc).__name__}: {exc}",
        )
        Candidate.objects.filter(
            pk=candidate_id, status=Candidate.Status.PROCESSING
        ).update(status=Candidate.Status.NEW)
        raise
    EvaluationRequest.objects.filter(pk=request_id).update(
        status=EvaluationRequest.Status.COMPLETED,
        evaluation=evaluation,
        completed_at=timezone.now(),
        last_error="",
    )
    return evaluation, False


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=1,  # Groq transient retry happens once in the service layer
)
def evaluate_candidate_task(self, candidate_id, evaluation_request_id=None):
    try:
        if evaluation_request_id:
            evaluation, _duplicate = process_evaluation_request(evaluation_request_id)
            return evaluation.pk if evaluation else None
        evaluation = run_evaluation(candidate_id)
        return evaluation.pk
    except Exception as exc:
        logger.exception("Evaluation failed for candidate %s", candidate_id)
        if self.request.retries >= self.max_retries:
            Candidate.objects.filter(pk=candidate_id, status=Candidate.Status.PROCESSING).update(
                status=Candidate.Status.NEW
            )
            candidate = Candidate.objects.filter(pk=candidate_id).first()
            if candidate:
                AuditEvent.objects.create(
                    workspace=candidate.workspace, action="candidate.evaluation_failed",
                    entity_type="candidate", entity_id=str(candidate.pk),
                    metadata={"error": f"{type(exc).__name__}: {exc}"},
                )
        raise


def queue_evaluation(candidate):
    """Create an idempotent evaluation request and dispatch it.

    Dispatch precedence: QStash when fully configured, then Celery when a
    broker/worker mode is configured, then eager in-process execution.
    Returns (evaluation_or_none, request, queued_bool). If QStash publishing
    fails, evaluation falls back to eager execution; a late QStash delivery
    for the same request is then a harmless duplicate callback.
    """
    cooldown = int(getattr(settings, "EVALUATION_COOLDOWN_SECONDS", 60) or 0)
    if cooldown:
        recent = EvaluationRequest.objects.filter(
            candidate=candidate,
            created_at__gte=timezone.now() - timezone.timedelta(seconds=cooldown),
            status__in=[EvaluationRequest.Status.QUEUED, EvaluationRequest.Status.RUNNING, EvaluationRequest.Status.COMPLETED],
        ).order_by("-created_at").first()
        if recent:
            return recent.evaluation, recent, recent.status in (EvaluationRequest.Status.QUEUED, EvaluationRequest.Status.RUNNING)
    if qstash_configured():
        mode = "qstash"
    elif not getattr(settings, "CELERY_TASK_ALWAYS_EAGER", True):
        mode = "celery"
    else:
        mode = "eager"
    req = EvaluationRequest.objects.create(
        workspace=candidate.workspace, candidate=candidate, dispatch_mode=mode
    )
    Candidate.objects.filter(pk=candidate.pk).update(status=Candidate.Status.PROCESSING)
    if mode == "qstash":
        try:
            message_id = publish_evaluation(req)
        except QStashError as exc:
            req.dispatch_mode = "qstash_fallback_eager"
            req.last_error = str(exc)
            req.save(update_fields=["dispatch_mode", "last_error", "updated_at"])
            AuditEvent.objects.create(
                workspace=candidate.workspace,
                action="candidate.evaluation_qstash_fallback",
                entity_type="candidate", entity_id=str(candidate.pk),
                metadata={"evaluation_request_id": req.pk, "error": str(exc)},
            )
            evaluation, _duplicate = process_evaluation_request(req.pk)
            req.refresh_from_db()
            return evaluation, req, False
        if message_id:
            req.qstash_message_id = message_id
            req.save(update_fields=["qstash_message_id", "updated_at"])
        return None, req, True
    if mode == "celery":
        evaluate_candidate_task.delay(candidate.pk, req.pk)
        return None, req, True
    evaluation, _duplicate = process_evaluation_request(req.pk)
    req.refresh_from_db()
    return evaluation, req, False


def trigger_evaluation(candidate):
    """Backward-compatible wrapper returning Evaluation or None if queued."""
    evaluation, _req, _queued = queue_evaluation(candidate)
    return evaluation

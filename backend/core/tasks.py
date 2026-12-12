import hashlib
import logging

from celery import shared_task
from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from .models import AuditEvent, Candidate, Evaluation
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
    today = timezone.localdate()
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


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=1,  # Groq transient retry happens once in the service layer
)
def evaluate_candidate_task(self, candidate_id):
    try:
        evaluation = run_evaluation(candidate_id)
        return evaluation.pk
    except Exception as exc:
        logger.exception("Evaluation failed for candidate %s", candidate_id)
        if self.request.retries >= self.max_retries:
            # Final failure: record state instead of leaving it processing forever.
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


def trigger_evaluation(candidate):
    """Queue via Celery, or run inline in eager/no-Redis mode.
    Returns the Evaluation in eager mode, else None."""
    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", True):
        return run_evaluation(candidate.pk)
    Candidate.objects.filter(pk=candidate.pk).update(status=Candidate.Status.PROCESSING)
    evaluate_candidate_task.delay(candidate.pk)
    return None

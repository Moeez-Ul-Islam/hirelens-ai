import logging

from celery import shared_task
from django.conf import settings

from .models import AuditEvent, Candidate, Evaluation
from .services.evaluation import evaluate_text

logger = logging.getLogger(__name__)


def run_evaluation(candidate_id):
    """Synchronous evaluation core used by the Celery task and eager mode."""
    candidate = Candidate.objects.select_related("workspace").get(pk=candidate_id)
    resume = candidate.resumes.first()
    text = resume.extracted_text if resume else ""
    parse_status = resume.parse_status if resume else "failed"
    result, error = evaluate_text(text, parse_status)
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
        error=error,
    )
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
        metadata={"method": result["method"], "evaluation_id": evaluation.pk},
    )
    return evaluation


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=3,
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

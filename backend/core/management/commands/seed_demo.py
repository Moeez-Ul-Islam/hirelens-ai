import hashlib
import os
import secrets

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.models import Candidate, Job, Membership, Resume, Workspace
from core.tasks import run_evaluation
from core.views import match_candidate_to_job

DEMO_EMAIL = "demo@hirelens.local"
DEMO_PASSWORD = os.environ.get("HIRELENS_DEMO_PASSWORD", "")

SAMPLE_JOBS = [
    {
        "title": "[Sample] Backend Developer (Django)",
        "description": "Sample job: build APIs with Python and Django, PostgreSQL, Docker.",
        "must_have_skills": ["python", "django", "postgresql", "rest api"],
        "preferred_skills": ["docker", "celery", "redis"],
        "min_experience_years": 2,
        "education": "Bachelor degree",
    },
    {
        "title": "[Sample] AI Automation Engineer",
        "description": "Sample job: LLM features, RAG, n8n automation, Python.",
        "must_have_skills": ["python", "llm", "rag"],
        "preferred_skills": ["langchain", "n8n", "fastapi"],
        "min_experience_years": 1,
        "education": "Bachelor degree",
    },
]

SAMPLE_CANDIDATES = [
    {
        "name": "Sample Candidate Ayesha Khan",
        "email": "ayesha.sample@example.com",
        "text": (
            "Ayesha Khan\nBackend Developer\nayesha.sample@example.com\n+92 300 1234567\n"
            "3 years of experience building Python and Django REST API services with PostgreSQL.\n"
            "Skills: Python, Django, PostgreSQL, Docker, Celery, Redis, Git, REST API\n"
            "Education: Bachelor degree in Computer Science, University of the Punjab\n"
            "Projects:\n"
            "Project: HireLens sample API built with Django and PostgreSQL serving 500 users.\n"
            "Project: Background job system using Celery and Redis for email processing.\n"
        ),
    },
    {
        "name": "Sample Candidate Bilal Ahmed",
        "email": "bilal.sample@example.com",
        "text": (
            "Bilal Ahmed\nAI Automation Engineer\nbilal.sample@example.com\n+92 321 7654321\n"
            "2 years of experience with Python, LLM applications and RAG pipelines.\n"
            "Skills: Python, LangChain, RAG, LLM, n8n, FastAPI, OpenAI, Docker\n"
            "Education: BS Computer Science, Sample University\n"
            "Projects:\n"
            "Project: RAG chatbot over company documents using LangChain and FastAPI.\n"
            "Project: n8n automation workflows connecting CRM and email tools.\n"
        ),
    },
    {
        "name": "Sample Candidate Chen Wei",
        "email": "chen.sample@example.com",
        "text": (
            "Chen Wei\nFrontend Developer\nchen.sample@example.com\n+65 9123 4567\n"
            "4 years of experience with React, TypeScript and Next.js.\n"
            "Skills: React, TypeScript, Next.js, JavaScript, HTML, CSS, Git\n"
            "Education: Bachelor degree in Software Engineering\n"
            "Projects:\n"
            "Project: Dashboard built with Next.js and TypeScript for analytics reporting.\n"
        ),
    },
]


class Command(BaseCommand):
    help = "Create idempotent demo user, workspace, sample jobs/candidates (is_sample=True)."

    def handle(self, *args, **options):
        if not settings.DEBUG and os.environ.get("ALLOW_DEMO_SEED") != "true":
            raise CommandError("Refusing to seed demo data outside DEBUG.")
        password = DEMO_PASSWORD or secrets.token_urlsafe(18)
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=DEMO_EMAIL, defaults={"email": DEMO_EMAIL, "first_name": "Demo"}
        )
        if created:
            user.set_password(password)
            user.save()
        workspace, _ = Workspace.objects.get_or_create(
            slug="demo-workspace", defaults={"name": "Demo Workspace"}
        )
        Membership.objects.get_or_create(
            workspace=workspace, user=user, defaults={"role": Membership.Role.OWNER}
        )

        jobs = []
        for spec in SAMPLE_JOBS:
            job, _ = Job.objects.get_or_create(
                workspace=workspace, title=spec["title"],
                defaults={**spec, "is_sample": True},
            )
            jobs.append(job)

        for spec in SAMPLE_CANDIDATES:
            candidate, cand_created = Candidate.objects.get_or_create(
                workspace=workspace, email=spec["email"],
                defaults={"name": spec["name"], "source": Candidate.Source.SAMPLE, "is_sample": True},
            )
            if cand_created or not candidate.resumes.exists():
                Resume.objects.create(
                    workspace=workspace, candidate=candidate,
                    original_name="sample-resume.txt",
                    sha256=hashlib.sha256(spec["text"].encode()).hexdigest(),
                    extracted_text=spec["text"],
                    parse_status=Resume.ParseStatus.PARSED,
                    is_sample=True,
                )
            if not candidate.evaluations.exists():
                # Local fallback unless GROQ_API_KEY is configured.
                run_evaluation(candidate.pk)
            candidate.refresh_from_db()
            for job in jobs:
                match_candidate_to_job(workspace, job, candidate)

        self.stdout.write(self.style.SUCCESS(
            f"Demo ready: {DEMO_EMAIL} / {password if created else '<existing password unchanged>'} "
            f"(workspace '{workspace.slug}', {len(jobs)} sample jobs, "
            f"{len(SAMPLE_CANDIDATES)} sample candidates)"
        ))

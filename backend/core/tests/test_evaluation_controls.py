import re
"""Hallucination and API-cost controls for Groq evaluation. All offline:
httpx.post is mocked, no live Groq call is ever made."""
import json
from unittest.mock import MagicMock, patch

import httpx
from django.test import TestCase, override_settings

from core.models import Candidate, Evaluation, Resume, Workspace
from core.services.evaluation import groq_evaluation, verify_evidence
from core.tasks import run_evaluation

RESUME = (
    "Ayesha Khan\nBackend Developer\n"
    "Built Django REST APIs with PostgreSQL and Celery for three years.\n"
    "Skills: Python, Django, PostgreSQL, Docker\n"
    "Project: HireLens screening dashboard with deterministic scoring.\n"
)

GROQ_BODY = {
    "choices": [{"message": {"content": json.dumps({
        "key_qualities": [
            {"quality": "Backend development",
             "evidence": "Built Django REST APIs with PostgreSQL and Celery",
             "skills": ["Django"], "confidence": "high"},
            {"quality": "Quantum computing research",
             "evidence": "Published twelve papers on quantum error correction at CERN",
             "skills": ["Quantum"], "confidence": "high"},
            {"quality": "Dashboard delivery",
             "evidence": "screening dashboard scoring deterministic HireLens project",
             "skills": [], "confidence": "high"},
        ],
        "strengths": ["Backend depth"], "gaps": [], "risks": [],
        "interview_questions": ["Explain your Django API design."],
    })}}],
    "usage": {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500},
}


def fake_response(status=200, body=None):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = body or GROQ_BODY
    resp.request = MagicMock()
    if status >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            "error", request=resp.request, response=resp)
    else:
        resp.raise_for_status.return_value = None
    return resp


@override_settings(GROQ_API_KEY="test-key", GROQ_MODEL="test-model",
                   GROQ_MAX_OUTPUT_TOKENS=321, GROQ_RESUME_CHAR_BUDGET=200,
                   GROQ_INPUT_COST_PER_1M_USD=1.0, GROQ_OUTPUT_COST_PER_1M_USD=2.0)
class GroqControlTests(TestCase):
    def test_unsupported_evidence_dropped_and_usage_cost_logged(self):
        with patch("httpx.post", return_value=fake_response()) as post:
            result = groq_evaluation(RESUME)
        qualities = [q["quality"] for q in result["key_qualities"]]
        self.assertIn("Backend development", qualities)
        self.assertNotIn("Quantum computing research", qualities)
        self.assertEqual(result["evidence_verification"]["dropped"], 1)
        self.assertTrue(any("dropped" in r for r in result["risks"]))
        self.assertEqual(result["usage"]["total_tokens"], 1500)
        # 1000 input @ $1/1M + 500 output @ $2/1M = $0.002
        self.assertEqual(result["estimated_cost_usd"], 0.002)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["max_tokens"], 321)
        prompt = payload["messages"][0]["content"]
        match=re.search(r"<(RESUME_[0-9a-f]+)>\n(.*)\n</\1>", prompt, re.S)
        self.assertIsNotNone(match)
        self.assertLessEqual(len(match.group(2).strip()), 200)

    def test_transient_failure_retries_exactly_once(self):
        with patch("httpx.post", side_effect=[fake_response(500), fake_response()]) as post:
            result = groq_evaluation(RESUME)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(result["method"], "groq")

    def test_non_transient_failure_does_not_retry(self):
        with patch("httpx.post", return_value=fake_response(400)) as post:
            with self.assertRaises(httpx.HTTPStatusError):
                groq_evaluation(RESUME)
        self.assertEqual(post.call_count, 1)

    def test_partial_evidence_downgraded_to_low_confidence(self):
        kept, report = verify_evidence(
            [{"quality": "Delivery", "evidence": "dashboard deterministic quantum blockchain",
              "skills": [], "confidence": "high"}], RESUME)
        self.assertEqual(report["downgraded"], 1)
        self.assertEqual(kept[0]["confidence"], "low")
        self.assertEqual(kept[0]["evidence_status"], "partial")


@override_settings(GROQ_API_KEY="test-key", GROQ_MODEL="test-model",
                   WORKSPACE_DAILY_EVAL_LIMIT=100,
                   WORKSPACE_DAILY_TOKEN_LIMIT=500000,
                   WORKSPACE_DAILY_COST_LIMIT_USD=0)
class CacheAndBudgetTests(TestCase):
    def setUp(self):
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.candidate = Candidate.objects.create(
            workspace=self.workspace, name="Ayesha", source="upload")
        self.resume = Resume.objects.create(
            workspace=self.workspace, candidate=self.candidate,
            original_name="cv.pdf", sha256="a" * 64,
            extracted_text=RESUME, parse_status="parsed")

    def test_second_evaluation_is_cache_hit_with_zero_cost(self):
        with patch("httpx.post", return_value=fake_response()) as post:
            first = run_evaluation(self.candidate.pk)
            second = run_evaluation(self.candidate.pk)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(first.method, "groq")
        self.assertTrue(second.usage["cached"])
        self.assertEqual(second.estimated_cost_usd, 0)
        self.assertEqual(second.cache_key, first.cache_key)

    @override_settings(WORKSPACE_DAILY_EVAL_LIMIT=1)
    def test_daily_budget_exhaustion_falls_back_locally(self):
        with patch("httpx.post", return_value=fake_response()) as post:
            run_evaluation(self.candidate.pk)
            other = Candidate.objects.create(
                workspace=self.workspace, name="Bilal", source="upload")
            Resume.objects.create(
                workspace=self.workspace, candidate=other,
                original_name="cv2.pdf", sha256="b" * 64,
                extracted_text=RESUME.replace("Ayesha", "Bilal"),
                parse_status="parsed")
            result = run_evaluation(other.pk)
        self.assertEqual(post.call_count, 1)  # second never called the API
        self.assertEqual(result.method, "local_fallback")
        self.assertIn("Daily workspace AI evaluation limit", result.error)
        self.assertEqual(
            Evaluation.objects.filter(method="groq").count(), 1)

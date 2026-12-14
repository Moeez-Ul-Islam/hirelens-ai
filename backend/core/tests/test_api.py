import base64
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.models import Candidate, Job
from core.tests.test_scoring_parsing import RESUME_TEXT, make_docx_bytes, make_pdf_bytes

TEST_MEDIA = tempfile.mkdtemp(prefix="hirelens-test-media-")


@override_settings(MEDIA_ROOT=TEST_MEDIA, GROQ_API_KEY="", )
class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def register(self, email="hr@example.com", company="Acme"):
        response = self.client.post("/api/auth/register", {
            "email": email, "password": "Password123!", "name": "HR Person",
            "company_name": company,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def auth_client(self, email="hr@example.com", company="Acme"):
        data = self.register(email, company)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {data['token']}")
        return client, data

    def test_health_and_register_login_me(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        data = self.register()
        self.assertEqual(data["workspace"]["name"], "Acme")
        login = self.client.post("/api/auth/login", {
            "email": "hr@example.com", "password": "Password123!",
        }, format="json")
        self.assertEqual(login.status_code, 200)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {login.data['token']}")
        me = client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["user"]["memberships"][0]["role"], "owner")

    def test_upload_flow_evaluates_and_matches(self):
        client, _ = self.auth_client()
        job = client.post("/api/jobs/", {
            "title": "Backend Developer", "description": "Django APIs",
            "must_have_skills": ["python", "django", "postgresql"],
            "preferred_skills": ["docker"], "min_experience_years": 2,
            "education": "Bachelor degree",
        }, format="json")
        self.assertEqual(job.status_code, 201, job.content)

        upload = client.post("/api/candidates/upload", {
            "file": SimpleUploadedFile("resume.docx", make_docx_bytes(RESUME_TEXT)),
            "job_id": job.data["id"],
        }, format="multipart")
        self.assertEqual(upload.status_code, 201, upload.content)
        candidate = upload.data["candidate"]
        self.assertEqual(candidate["status"], "evaluated")
        self.assertEqual(upload.data["evaluation"]["method"], "local_fallback")
        self.assertTrue(upload.data["evaluation"]["key_qualities"])
        self.assertGreater(upload.data["match"]["score"], 50)
        self.assertIn("must_have_skills", upload.data["match"]["breakdown"])

        # Duplicate file hash returns existing candidate, no new row.
        again = client.post("/api/candidates/upload", {
            "file": SimpleUploadedFile("resume.docx", make_docx_bytes(RESUME_TEXT)),
        }, format="multipart")
        self.assertEqual(again.status_code, 200)
        self.assertTrue(again.data["duplicate"])
        self.assertEqual(Candidate.objects.count(), 1)

        # Status PATCH + search/filter.
        patched = client.patch(f"/api/candidates/{candidate['id']}/",
                               {"status": "shortlisted"}, format="json")
        self.assertEqual(patched.data["status"], "shortlisted")
        listed = client.get("/api/candidates/?status=shortlisted&search=test@example.com")
        self.assertEqual(len(listed.data["results"]), 1)

        # Authenticated resume download.
        download = client.get(f"/api/candidates/{candidate['id']}/resume/download")
        self.assertEqual(download.status_code, 200)

        # Dashboard + settings (no secret values).
        stats = client.get("/api/dashboard/stats")
        self.assertEqual(stats.data["total_candidates"], 1)
        settings_resp = client.get("/api/settings")
        self.assertIn("inbound_email", settings_resp.data)
        self.assertNotIn("inbound_secret", settings_resp.data)

    def test_workspace_isolation(self):
        client_a, _ = self.auth_client("a@example.com", "Alpha")
        client_b, _ = self.auth_client("b@example.com", "Beta")
        upload = client_a.post("/api/candidates/upload", {
            "file": SimpleUploadedFile("resume.pdf", make_pdf_bytes(RESUME_TEXT)),
        }, format="multipart")
        candidate_id = upload.data["candidate"]["id"]
        self.assertEqual(client_b.get("/api/candidates/").data["count"], 0)
        self.assertEqual(client_b.get(f"/api/candidates/{candidate_id}/").status_code, 404)
        self.assertEqual(
            client_b.get(f"/api/candidates/{candidate_id}/resume/download").status_code, 404)
        job = client_a.post("/api/jobs/", {"title": "Secret Job"}, format="json")
        self.assertEqual(client_b.get("/api/jobs/").data["count"], 0)
        self.assertEqual(
            client_b.post(f"/api/jobs/{job.data['id']}/match/{candidate_id}").status_code, 404)

    def test_job_match_endpoint_and_list(self):
        client, _ = self.auth_client()
        upload = client.post("/api/candidates/upload", {
            "file": SimpleUploadedFile("resume.docx", make_docx_bytes(RESUME_TEXT)),
        }, format="multipart")
        candidate_id = upload.data["candidate"]["id"]
        job = client.post("/api/jobs/", {
            "title": "Backend Developer",
            "must_have_skills": ["python", "django"], "preferred_skills": [],
            "min_experience_years": 1, "education": "",
        }, format="json")
        match = client.post(f"/api/jobs/{job.data['id']}/match/{candidate_id}")
        self.assertEqual(match.status_code, 200, match.content)
        self.assertIn("python", match.data["matched_skills"])
        matches = client.get(f"/api/jobs/{job.data['id']}/matches/")
        self.assertEqual(len(matches.data), 1)

    def test_inbound_webhook_secret_and_duplicate(self):
        client, data = self.auth_client()
        slug = data["workspace"]["slug"]
        rotated = client.post("/api/settings", {"rotate_inbound_secret": True}, format="json")
        secret = rotated.data["inbound_secret"]
        payload = {
            "workspace_slug": slug, "message_id": "msg-1",
            "from_email": "candidate@example.com", "subject": "Application",
            "body_text": "Please find my resume attached.",
            "attachments": [{
                "filename": "resume.docx",
                "content_base64": base64.b64encode(make_docx_bytes(RESUME_TEXT)).decode(),
            }],
        }
        bad = self.client.post("/api/inbound/email", payload, format="json",
                               HTTP_X_HIRELENS_SECRET="wrong")
        self.assertEqual(bad.status_code, 401)

        ok = self.client.post("/api/inbound/email", payload, format="json",
                              HTTP_X_HIRELENS_SECRET=secret)
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(ok.data["candidate"]["source"], "email")
        self.assertEqual(ok.data["candidate"]["status"], "evaluated")

        duplicate = self.client.post("/api/inbound/email", payload, format="json",
                                     HTTP_X_HIRELENS_SECRET=secret)
        self.assertEqual(duplicate.status_code, 200)
        self.assertTrue(duplicate.data["duplicate"])
        self.assertEqual(Candidate.objects.count(), 1)

    def test_upload_rejects_bad_file(self):
        client, _ = self.auth_client()
        response = client.post("/api/candidates/upload", {
            "file": SimpleUploadedFile("resume.pdf", b"not really a pdf"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)

    def test_seed_demo_idempotent(self):
        from django.core.management import call_command

        with override_settings(DEBUG=True):
            call_command("seed_demo")
            call_command("seed_demo")
        self.assertEqual(Candidate.objects.filter(is_sample=True).count(), 3)
        self.assertEqual(Job.objects.filter(is_sample=True).count(), 2)
        for candidate in Candidate.objects.filter(is_sample=True):
            self.assertTrue(candidate.evaluations.exists())
            self.assertEqual(candidate.evaluations.first().method, "local_fallback")

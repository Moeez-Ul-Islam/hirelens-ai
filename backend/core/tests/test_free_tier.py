import base64
import hashlib
import hmac
import json
import tempfile
import time
from unittest.mock import Mock, patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.models import Candidate, DirectUploadIntent, Evaluation, EvaluationRequest
from core.tests.test_scoring_parsing import RESUME_TEXT, make_docx_bytes

TEST_MEDIA = tempfile.mkdtemp(prefix="hirelens-free-tier-media-")
CALLBACK = "https://hirelens.example/api/internal/qstash/evaluate/"


def b64url(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def qstash_signature(raw_body, key="current-key", url=CALLBACK):
    now = int(time.time())
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64url(json.dumps({
        "iss": "Upstash", "sub": url, "exp": now + 300, "nbf": now - 5,
        "iat": now, "jti": "test-jti",
        "body": b64url(hashlib.sha256(raw_body).digest()),
    }).encode())
    signing_input = f"{header}.{payload}".encode()
    signature = b64url(hmac.new(key.encode(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


@override_settings(
    MEDIA_ROOT=TEST_MEDIA, GROQ_API_KEY="", 
    QSTASH_TOKEN="qstash-token", QSTASH_CALLBACK_URL=CALLBACK,
    QSTASH_CURRENT_SIGNING_KEY="current-key", QSTASH_NEXT_SIGNING_KEY="next-key",
    QSTASH_API_URL="https://qstash.example", QSTASH_RETRIES=3,
)
class QStashTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        register = self.client.post("/api/auth/register", {
            "email": "hr@example.com", "password": "Password123!",
            "name": "HR Person", "company_name": "Acme",
        }, format="json")
        self.assertEqual(register.status_code, 201, register.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {register.data['token']}")
        self.workspace_id = register.data["workspace"]["id"]

    def test_upload_dispatches_to_qstash_and_callback_is_idempotent(self):
        publish_response = Mock()
        publish_response.json.return_value = {"messageId": "msg-123"}
        publish_response.raise_for_status.return_value = None
        with patch("core.services.qstash.httpx.post", return_value=publish_response) as publish:
            upload = self.client.post("/api/candidates/upload", {
                "file": _uploaded_docx(),
            }, format="multipart")
        self.assertEqual(upload.status_code, 201, upload.content)
        self.assertTrue(upload.data["queued"])
        self.assertEqual(upload.data["candidate"]["status"], "processing")
        self.assertEqual(Evaluation.objects.count(), 0)
        req = EvaluationRequest.objects.get(pk=upload.data["evaluation_request_id"])
        self.assertEqual(req.dispatch_mode, "qstash")
        self.assertEqual(req.qstash_message_id, "msg-123")
        publish.assert_called_once()
        _args, kwargs = publish.call_args
        self.assertEqual(kwargs["headers"]["Upstash-Deduplication-Id"], str(req.idempotency_key))
        self.assertIn(CALLBACK, publish.call_args.args[0])

        payload = {
            "evaluation_request_id": req.pk,
            "idempotency_key": str(req.idempotency_key),
            "candidate_id": req.candidate_id,
            "workspace_id": self.workspace_id,
        }
        raw = json.dumps(payload, separators=(",", ":")).encode()
        bad = APIClient().post(
            "/api/internal/qstash/evaluate/", data=raw,
            content_type="application/json",
            HTTP_UPSTASH_SIGNATURE=qstash_signature(raw, key="wrong-key"),
        )
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(Evaluation.objects.count(), 0)

        # Next/rotation key is accepted too.
        ok = APIClient().post(
            "/api/internal/qstash/evaluate/", data=raw,
            content_type="application/json",
            HTTP_UPSTASH_SIGNATURE=qstash_signature(raw, key="next-key"),
        )
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertFalse(ok.data["duplicate"])
        self.assertEqual(Evaluation.objects.count(), 1)
        self.assertEqual(Candidate.objects.get(pk=req.candidate_id).status, "evaluated")

        again = APIClient().post(
            "/api/internal/qstash/evaluate/", data=raw,
            content_type="application/json",
            HTTP_UPSTASH_SIGNATURE=qstash_signature(raw),
        )
        self.assertEqual(again.status_code, 200, again.content)
        self.assertTrue(again.data["duplicate"])
        self.assertEqual(Evaluation.objects.count(), 1)
        req.refresh_from_db()
        self.assertEqual(req.status, EvaluationRequest.Status.COMPLETED)
        self.assertEqual(req.attempts, 1)


def _uploaded_docx():
    from django.core.files.uploadedfile import SimpleUploadedFile
    return SimpleUploadedFile(
        "resume.docx", make_docx_bytes(RESUME_TEXT),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@override_settings(
    MEDIA_ROOT=TEST_MEDIA, GROQ_API_KEY="", 
    QSTASH_TOKEN="", QSTASH_CALLBACK_URL="", QSTASH_CURRENT_SIGNING_KEY="",
    USE_S3_STORAGE=True, AWS_STORAGE_BUCKET_NAME="private-bucket",
)
class DirectUploadTests(TestCase):
    def setUp(self):
        self.data = make_docx_bytes(RESUME_TEXT)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.client, self.workspace_id = self._auth("hr@example.com", "Acme")
        self.other_client, _ = self._auth("other@example.com", "Other")

    def _auth(self, email, company):
        client = APIClient()
        register = client.post("/api/auth/register", {
            "email": email, "password": "Password123!",
            "name": "HR Person", "company_name": company,
        }, format="json")
        self.assertEqual(register.status_code, 201, register.content)
        client.credentials(HTTP_AUTHORIZATION=f"Token {register.data['token']}")
        return client, register.data["workspace"]["id"]

    def _presign(self, client=None):
        with patch("core.views.create_presigned_put", return_value="https://r2.example/put?sig=test"):
            return (client or self.client).post("/api/candidates/upload/presign/", {
                "filename": "resume.docx",
                "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "size_bytes": len(self.data), "sha256": self.sha256,
            }, format="json")

    def test_presign_is_authenticated_and_workspace_scoped(self):
        self.assertEqual(APIClient().post("/api/candidates/upload/presign/", {}, format="json").status_code, 401)
        response = self._presign()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.data["direct_upload"])
        self.assertTrue(response.data["object_key"].startswith(
            f"workspaces/{self.workspace_id}/resumes/direct/"))
        intent = DirectUploadIntent.objects.get(pk=response.data["upload_id"])
        self.assertEqual(intent.workspace_id, self.workspace_id)
        self.assertEqual(intent.sha256, self.sha256)

    def test_complete_validates_object_and_repeat_is_idempotent(self):
        presign = self._presign()
        payload = {"upload_id": presign.data["upload_id"], "object_key": presign.data["object_key"]}
        # Another workspace/user cannot complete this intent.
        forbidden = self.other_client.post("/api/candidates/upload/complete/", payload, format="json")
        self.assertEqual(forbidden.status_code, 404)

        with patch("core.views.head_object", return_value={
            "ContentLength": len(self.data),
            "ContentType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }), patch("core.views.get_object_bytes", return_value=self.data), patch("core.views.copy_object") as copy_mock, patch("core.views.delete_object") as delete_mock:
            complete = self.client.post("/api/candidates/upload/complete/", payload, format="json")
            copy_mock.assert_called_once()
            delete_mock.assert_called_once_with(presign.data["object_key"])
        self.assertEqual(complete.status_code, 201, complete.content)
        self.assertFalse(complete.data["duplicate"])
        self.assertEqual(complete.data["candidate"]["status"], "evaluated")
        self.assertEqual(Candidate.objects.count(), 1)
        self.assertEqual(Evaluation.objects.count(), 1)
        resume = Candidate.objects.get().resumes.get()
        self.assertIn("/resumes/final/", resume.file.name)
        self.assertNotEqual(resume.file.name, presign.data["object_key"])
        self.assertEqual(resume.sha256, self.sha256)

        repeat = self.client.post("/api/candidates/upload/complete/", payload, format="json")
        self.assertEqual(repeat.status_code, 200, repeat.content)
        self.assertTrue(repeat.data["duplicate"])
        self.assertEqual(Candidate.objects.count(), 1)
        self.assertEqual(Evaluation.objects.count(), 1)

    def test_complete_rejects_hash_mismatch_and_deletes_object(self):
        presign = self._presign()
        payload = {"upload_id": presign.data["upload_id"], "object_key": presign.data["object_key"]}
        other_data = make_docx_bytes(RESUME_TEXT + "\nDifferent candidate text for hash mismatch.")
        with patch("core.views.head_object", return_value={
            "ContentLength": len(self.data),
            "ContentType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }), patch("core.views.get_object_bytes", return_value=other_data), \
                patch("core.views.delete_object") as delete:
            response = self.client.post("/api/candidates/upload/complete/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        delete.assert_called_once_with(presign.data["object_key"])
        self.assertEqual(Candidate.objects.count(), 0)

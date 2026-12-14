"""Upstash QStash dispatch and signature verification.

QStash is used only as a free-tier HTTP queue: HireLens publishes a small
JSON message and QStash later POSTs it to the protected internal callback.
No QStash SDK dependency is needed. Publishing is one HTTPS request and
delivery verification implements Upstash's documented HS256 JWT checks with
the Python standard library.
"""
import base64
import hashlib
import hmac
import json
import time

import httpx
from django.conf import settings


class QStashError(RuntimeError):
    pass


def qstash_configured():
    return bool(
        getattr(settings, "QSTASH_TOKEN", "")
        and getattr(settings, "QSTASH_CALLBACK_URL", "")
        and getattr(settings, "QSTASH_CURRENT_SIGNING_KEY", "")
    )


def publish_evaluation(evaluation_request):
    """Publish one evaluation request. Returns QStash's message id.

    The database idempotency key is also QStash's deduplication id, so a
    repeated publish attempt for the same request is accepted by QStash but
    not enqueued twice.
    """
    if not qstash_configured():
        raise QStashError("QStash is not configured.")
    callback_url = settings.QSTASH_CALLBACK_URL
    if not callback_url.startswith("https://"):
        raise QStashError("QSTASH_CALLBACK_URL must be an HTTPS URL.")
    api_url = (getattr(settings, "QSTASH_API_URL", "") or "https://qstash.upstash.io").rstrip("/")
    payload = {
        "evaluation_request_id": evaluation_request.pk,
        "idempotency_key": str(evaluation_request.idempotency_key),
        "candidate_id": evaluation_request.candidate_id,
        "workspace_id": evaluation_request.workspace_id,
    }
    headers = {
        "Authorization": f"Bearer {settings.QSTASH_TOKEN}",
        "Content-Type": "application/json",
        "Upstash-Method": "POST",
        "Upstash-Retries": str(getattr(settings, "QSTASH_RETRIES", 3)),
        "Upstash-Deduplication-Id": str(evaluation_request.idempotency_key),
        "Upstash-Label": "hirelens-evaluation",
    }
    timeout = float(getattr(settings, "QSTASH_PUBLISH_TIMEOUT_SECONDS", 10))
    try:
        response = httpx.post(
            f"{api_url}/v2/publish/{callback_url}",
            headers=headers,
            content=json.dumps(payload, separators=(",", ":")).encode(),
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        raise QStashError(f"QStash publish failed: {type(exc).__name__}: {exc}") from exc
    if isinstance(data, list):
        data = data[0] if data else {}
    return str(data.get("messageId") or data.get("message_id") or "")


def _b64url_decode(value):
    value = value.encode() if isinstance(value, str) else value
    return base64.urlsafe_b64decode(value + b"=" * (-len(value) % 4))


def _b64url_encode(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def verify_qstash_signature(signature, raw_body, expected_url, now=None):
    """Verify an Upstash-Signature JWT against current/next signing keys.

    Checks HS256, issuer, subject URL, expiry/not-before and the SHA-256
    hash of the exact raw request body, as documented by Upstash.
    """
    keys = [
        getattr(settings, "QSTASH_CURRENT_SIGNING_KEY", ""),
        getattr(settings, "QSTASH_NEXT_SIGNING_KEY", ""),
    ]
    keys = [key for key in keys if key]
    if not keys or not signature:
        return False
    parts = signature.split(".")
    if len(parts) != 3:
        return False
    header_b64, payload_b64, signature_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
        supplied_signature = _b64url_decode(signature_b64)
    except Exception:
        return False
    if header.get("alg") != "HS256":
        return False
    signing_input = f"{header_b64}.{payload_b64}".encode()
    signature_ok = False
    for key in keys:
        expected = hmac.new(key.encode(), signing_input, hashlib.sha256).digest()
        if hmac.compare_digest(expected, supplied_signature):
            signature_ok = True
            break
    if not signature_ok:
        return False

    now = int(time.time() if now is None else now)
    tolerance = int(getattr(settings, "QSTASH_CLOCK_TOLERANCE_SECONDS", 30))
    try:
        exp = int(payload["exp"])
        nbf = int(payload["nbf"])
    except Exception:
        return False
    if now > exp + tolerance or now + tolerance < nbf:
        return False
    if payload.get("iss") != "Upstash":
        return False
    if not expected_url or payload.get("sub") != expected_url:
        return False
    body_hash = _b64url_encode(hashlib.sha256(raw_body or b"").digest())
    supplied_hash = str(payload.get("body") or "").rstrip("=")
    return hmac.compare_digest(body_hash, supplied_hash)

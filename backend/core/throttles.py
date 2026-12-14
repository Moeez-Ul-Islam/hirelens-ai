import hashlib
import time

from django.conf import settings
from django.db import transaction
from django.db.models import F
from rest_framework.throttling import BaseThrottle

from .models import RateLimitBucket


def client_ip(request):
    # Only trust forwarded IP when explicitly configured behind a known proxy.
    if getattr(settings, "TRUST_X_FORWARDED_FOR", False):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _hit(scope, identity, limit, window_seconds):
    if limit <= 0:
        return True, 0
    now = int(time.time())
    window_start = now - (now % window_seconds)
    key = hashlib.sha256(f"{scope}|{identity}|{window_start}".encode()).hexdigest()
    with transaction.atomic():
        bucket, _ = RateLimitBucket.objects.select_for_update().get_or_create(
            key=key, defaults={"scope": scope, "window_start": window_start, "count": 0}
        )
        RateLimitBucket.objects.filter(pk=bucket.pk).update(count=F("count") + 1)
        bucket.refresh_from_db(fields=["count"])
        # Opportunistic cleanup of old buckets.
        RateLimitBucket.objects.filter(window_start__lt=now - 86400).delete()
    return bucket.count <= limit, max(1, window_start + window_seconds - now)


class ScopedRateThrottle(BaseThrottle):
    scope = "general"
    # (identity_kind, limit_setting, default_limit, window_seconds)
    rules = (("ip", "RATE_LIMIT_ANON_PER_HOUR", 300, 3600),)

    def allow_request(self, request, view):
        self.wait_seconds = 0
        for kind, setting_name, default, window in self.rules:
            if kind == "user" and getattr(request.user, "is_authenticated", False):
                identity = f"user:{request.user.pk}"
            elif kind == "email":
                email = ""
                try:
                    email = str(request.data.get("email") or request.data.get("username") or "").strip().lower()
                except Exception:
                    email = ""
                identity = f"email:{email or client_ip(request)}"
            elif kind == "workspace":
                identity = f"workspace:{request.headers.get('X-Workspace-Id') or 'default'}:{client_ip(request)}"
            else:
                identity = f"ip:{client_ip(request)}"
            limit = int(getattr(settings, setting_name, default) or 0)
            allowed, wait = _hit(f"{self.scope}:{kind}", identity, limit, window)
            if not allowed:
                self.wait_seconds = wait
                return False
        return True

    def wait(self):
        return getattr(self, "wait_seconds", 60)


class GeneralUserThrottle(ScopedRateThrottle):
    scope = "general"
    rules = (("user", "RATE_LIMIT_USER_PER_HOUR", 1200, 3600), ("ip", "RATE_LIMIT_IP_PER_HOUR", 3000, 3600))


class LoginThrottle(ScopedRateThrottle):
    scope = "login"
    rules = (("ip", "RATE_LIMIT_LOGIN_IP_15MIN", 30, 900), ("email", "RATE_LIMIT_LOGIN_EMAIL_15MIN", 10, 900))


class RegisterThrottle(ScopedRateThrottle):
    scope = "register"
    rules = (("ip", "RATE_LIMIT_REGISTER_IP_HOUR", 10, 3600), ("email", "RATE_LIMIT_REGISTER_EMAIL_HOUR", 5, 3600))


class SensitiveActionThrottle(ScopedRateThrottle):
    scope = "sensitive"
    rules = (("user", "RATE_LIMIT_SENSITIVE_USER_HOUR", 120, 3600), ("ip", "RATE_LIMIT_SENSITIVE_IP_HOUR", 300, 3600))


class InboundThrottle(ScopedRateThrottle):
    scope = "inbound"
    rules = (("ip", "RATE_LIMIT_INBOUND_IP_HOUR", 120, 3600),)


class PasswordResetThrottle(ScopedRateThrottle):
    scope = "password-reset"
    rules = (("ip", "RATE_LIMIT_RESET_IP_HOUR", 10, 3600), ("email", "RATE_LIMIT_RESET_EMAIL_HOUR", 5, 3600))

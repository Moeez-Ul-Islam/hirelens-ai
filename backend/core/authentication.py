import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import ApiToken


def hash_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_token(user):
    raw = secrets.token_urlsafe(48)
    ttl_days = int(getattr(settings, "API_TOKEN_TTL_DAYS", 7) or 7)
    ApiToken.objects.create(
        user=user, key_hash=hash_token(raw),
        expires_at=timezone.now() + timedelta(days=ttl_days),
    )
    return raw


class ExpiringTokenAuthentication(BaseAuthentication):
    keyword = "Token"

    def authenticate(self, request):
        auth = get_authorization_header(request).split()
        if not auth or auth[0].lower() != self.keyword.lower().encode():
            return None
        if len(auth) != 2:
            raise AuthenticationFailed("Invalid token header.")
        try:
            raw = auth[1].decode()
        except UnicodeDecodeError:
            raise AuthenticationFailed("Invalid token.")
        token = ApiToken.objects.select_related("user").filter(key_hash=hash_token(raw)).first()
        if token is None or token.revoked_at or token.expires_at <= timezone.now() or not token.user.is_active:
            raise AuthenticationFailed("Invalid or expired token.")
        # Avoid a DB write on every request; hourly granularity is enough.
        if token.last_used_at is None or token.last_used_at < timezone.now() - timedelta(hours=1):
            token.last_used_at = timezone.now()
            token.save(update_fields=["last_used_at"])
        return token.user, token

    def authenticate_header(self, request):
        return self.keyword

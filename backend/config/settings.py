import os
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

import dj_database_url

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


DEBUG = _env_bool("DJANGO_DEBUG", True)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false."
        )
    SECRET_KEY = "dev-only-insecure-key-change-me"

# Hosts come from DJANGO_ALLOWED_HOSTS (comma separated; Django subdomain
# wildcards such as ".vercel.app" or ".onrender.com" are supported).
# Vercel also injects VERCEL_URL / VERCEL_PROJECT_PRODUCTION_URL; trust those
# exact hostnames automatically so preview/production domains work without
# hard-coding them.
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
for _vercel_var in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
    _host = urlparse(
        os.environ.get(_vercel_var, "")
        if "://" in os.environ.get(_vercel_var, "")
        else f"https://{os.environ.get(_vercel_var, '')}"
    ).hostname
    if _host and _host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_host)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "core",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serves collected static files (Django admin) from the
    # container itself; no separate static host needed.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ]},
    }
]

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if DATABASE_URL:
    # Neon pooled URL works as-is (include ?sslmode=require in the URL).
    DATABASES = {"default": dj_database_url.parse(
        DATABASE_URL, conn_max_age=600, conn_health_checks=True)}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Private media: never served statically and never exposed as a public URL;
# files are streamed only by the authenticated, workspace-checked download
# endpoint (resume.file.open(...)), which works with either storage backend.
MEDIA_ROOT = Path(os.environ["MEDIA_ROOT"]) if os.environ.get("MEDIA_ROOT") else BASE_DIR / "private_media"
MEDIA_URL = "/private-media-not-served/"

# Durable private resume storage. When a bucket plus credentials are set,
# resumes go to S3/R2-compatible object storage (private ACL, signed URLs
# only, and the app still streams downloads itself). Otherwise local disk.
AWS_STORAGE_BUCKET_NAME = os.environ.get("AWS_STORAGE_BUCKET_NAME", "")
AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
AWS_S3_ENDPOINT_URL = os.environ.get("AWS_S3_ENDPOINT_URL", "") or None
AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME", "auto")
USE_S3_STORAGE = bool(
    AWS_STORAGE_BUCKET_NAME and AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY
)
if USE_S3_STORAGE:
    _default_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": AWS_STORAGE_BUCKET_NAME,
            "access_key": AWS_ACCESS_KEY_ID,
            "secret_key": AWS_SECRET_ACCESS_KEY,
            "endpoint_url": AWS_S3_ENDPOINT_URL,
            "region_name": AWS_S3_REGION_NAME,
            "default_acl": "private",
            "querystring_auth": True,
            "file_overwrite": False,
            "custom_domain": None,
        },
    }
else:
    _default_storage = {"BACKEND": "django.core.files.storage.FileSystemStorage"}
STORAGES = {
    "default": _default_storage,
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024

# Same-origin production (Vercel Services rewrites) needs no CORS at all, so
# the production default is empty. Local dev defaults to the Next.js origin.
# Set CORS_ALLOWED_ORIGINS only for a genuinely separate frontend origin.
CORS_ALLOWED_ORIGINS = _env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000" if DEBUG else "",
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = _env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000" if DEBUG else "",
)
for _host in list(ALLOWED_HOSTS):
    if _host.startswith("."):
        _origin = f"https://*{_host}"
    elif _host not in ("localhost", "127.0.0.1", "*"):
        _origin = f"https://{_host}"
    else:
        continue
    if _origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_origin)

# Production transport/cookie hardening. Vercel and Render terminate TLS at
# their edge and forward the original scheme, hence the proxy header trust.
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = _env_bool("DJANGO_USE_X_FORWARDED_HOST", True)
    SECURE_SSL_REDIRECT = _env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    # Platform health checks may arrive over plain HTTP internally.
    SECURE_REDIRECT_EXEMPT = [r"^api/health/?$"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", True)
    SECURE_HSTS_PRELOAD = _env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}

# Celery / Redis. Eager fallback when explicitly requested or no broker configured.
REDIS_URL = os.environ.get("REDIS_URL", "")
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "") or REDIS_URL or "redis://localhost:6379/0"
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "") or REDIS_URL or "redis://localhost:6379/0"
# Without Redis there is no broker, so tasks run eagerly in-process. That
# keeps a single-container Vercel deployment functional, but it is NOT true
# background processing: a separate worker host plus Redis (Render blueprint
# or equivalent) is required for queued Celery execution.
CELERY_TASK_ALWAYS_EAGER = _env_bool("CELERY_TASK_ALWAYS_EAGER", False) or not REDIS_URL
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TASK_TRACK_STARTED = True

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_API_URL = os.environ.get("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")
# Hallucination / cost controls. Prompt version is part of the evaluation
# cache key, so bump it whenever the evaluation prompt changes materially.
GROQ_PROMPT_VERSION = os.environ.get("GROQ_PROMPT_VERSION", "v2-evidence-verified")
GROQ_MAX_OUTPUT_TOKENS = int(os.environ.get("GROQ_MAX_OUTPUT_TOKENS", "900"))
GROQ_RESUME_CHAR_BUDGET = int(os.environ.get("GROQ_RESUME_CHAR_BUDGET", "12000"))
# Cost estimation only (USD per 1M tokens). Set from current Groq pricing;
# zero means cost is reported as 0 and token/count budgets still apply.
GROQ_INPUT_COST_PER_1M_USD = float(os.environ.get("GROQ_INPUT_COST_PER_1M_USD", "0"))
GROQ_OUTPUT_COST_PER_1M_USD = float(os.environ.get("GROQ_OUTPUT_COST_PER_1M_USD", "0"))
# Per-workspace daily Groq budgets. Exceeding any enabled limit switches
# evaluation to the deterministic local fallback instead of calling the API.
# Set a limit to 0 to disable that specific limit.
WORKSPACE_DAILY_EVAL_LIMIT = int(os.environ.get("WORKSPACE_DAILY_EVAL_LIMIT", "100"))
WORKSPACE_DAILY_TOKEN_LIMIT = int(os.environ.get("WORKSPACE_DAILY_TOKEN_LIMIT", "500000"))
WORKSPACE_DAILY_COST_LIMIT_USD = float(os.environ.get("WORKSPACE_DAILY_COST_LIMIT_USD", "0"))
INBOUND_EMAIL_SECRET = os.environ.get("INBOUND_EMAIL_SECRET", "")
INBOUND_EMAIL_DOMAIN = os.environ.get("INBOUND_EMAIL_DOMAIN", "inbound.hirelens.local")

# Free-tier async dispatch through Upstash QStash. When token, callback URL
# and current signing key are all set, evaluations are published to QStash
# and delivered back to /api/internal/qstash/evaluate/. This replaces a paid
# always-on Celery worker in the Vercel Hobby deployment. Without QStash,
# the existing Celery/eager behaviour above is unchanged.
QSTASH_TOKEN = os.environ.get("QSTASH_TOKEN", "")
QSTASH_CURRENT_SIGNING_KEY = os.environ.get("QSTASH_CURRENT_SIGNING_KEY", "")
# Upstash calls the rotation key "next"; accept "previous" as an alias.
QSTASH_NEXT_SIGNING_KEY = (
    os.environ.get("QSTASH_NEXT_SIGNING_KEY", "")
    or os.environ.get("QSTASH_PREVIOUS_SIGNING_KEY", "")
)
QSTASH_CALLBACK_URL = os.environ.get("QSTASH_CALLBACK_URL", "")
QSTASH_API_URL = os.environ.get("QSTASH_API_URL", "https://qstash.upstash.io")
QSTASH_RETRIES = int(os.environ.get("QSTASH_RETRIES", "3"))
QSTASH_PUBLISH_TIMEOUT_SECONDS = float(os.environ.get("QSTASH_PUBLISH_TIMEOUT_SECONDS", "10"))
QSTASH_CLOCK_TOLERANCE_SECONDS = int(os.environ.get("QSTASH_CLOCK_TOLERANCE_SECONDS", "30"))
# A running request older than this may be reclaimed by a QStash retry if the
# original callback process died before recording completion/failure.
EVALUATION_REQUEST_STALE_SECONDS = int(os.environ.get("EVALUATION_REQUEST_STALE_SECONDS", "900"))
DIRECT_UPLOAD_URL_EXPIRY_SECONDS = int(os.environ.get("DIRECT_UPLOAD_URL_EXPIRY_SECONDS", "600"))

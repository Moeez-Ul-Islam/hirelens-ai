# HireLens AI backend — Django REST Framework + Celery (same image, two roles).
#
#   API:    gunicorn (default CMD below, or the compose `backend` command)
#   Worker: celery -A config worker ...   (compose `worker` service)
#
# Build:  docker build -t hirelens-backend ./backend
# Optional static collection at build time:
#         docker build --build-arg COLLECTSTATIC=true -t hirelens-backend ./backend
#         (only if the Django settings serve static files from the image;
#          a throwaway build-only secret key is used for that step)

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_WSGI_MODULE=config.wsgi \
    PORT=8000 \
    WEB_CONCURRENCY=3 \
    WEB_THREADS=2 \
    GUNICORN_TIMEOUT=120

WORKDIR /app

# System deps: build tools + libpq headers cover source builds of psycopg /
# cryptography-style wheels; curl is handy for debugging health endpoints.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first so code changes do not bust the pip layer cache.
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY . .

# Optional: bake collectstatic output into the image. Off by default because
# local/demo runs do not need it and production may serve static separately.
ARG COLLECTSTATIC=false
RUN mkdir -p /app/media /app/staticfiles \
    && if [ "$COLLECTSTATIC" = "true" ]; then \
         DJANGO_SECRET_KEY=build-only-not-a-real-secret \
         DJANGO_DEBUG=false \
         python manage.py collectstatic --noinput; \
       fi

# Run as a non-root user; media volume must be writable by it.
RUN useradd --create-home --uid 10001 app \
    && chown -R app:app /app
USER app

EXPOSE 8000

# TCP-level check (endpoint-agnostic). The HTTP health endpoint used by CD
# is GET /api/health/ — see README.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import os, socket; socket.create_connection(('127.0.0.1', int(os.environ.get('PORT', '8000'))), 3).close()" || exit 1

# Gunicorn via shell form so DJANGO_WSGI_MODULE / PORT / worker counts can be
# tuned per environment without rebuilding the image.
CMD ["sh", "-c", "exec gunicorn ${DJANGO_WSGI_MODULE:-config.wsgi}:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-3} --threads ${WEB_THREADS:-2} --timeout ${GUNICORN_TIMEOUT:-120} --graceful-timeout 30 --access-logfile - --error-logfile -"]

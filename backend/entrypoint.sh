#!/bin/sh
# HireLens backend container entrypoint.
#
# Default (no arguments): serve the API with gunicorn on $PORT.
#   - Vercel container service and Render web service both use this path.
#   - Migrations run ONLY when RUN_MIGRATIONS=true (default: false, safe).
#     Set it true for the first production deploy / a single release
#     instance, then back to false. Never enable it on every replica.
# With arguments: exec them instead, e.g. the Celery worker command from
# docker-compose / render.yaml:
#   celery -A config worker --loglevel=info
set -eu

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "RUN_MIGRATIONS=true: applying database migrations..."
  python manage.py migrate --noinput
fi

exec gunicorn "${DJANGO_WSGI_MODULE:-config.wsgi}:application" \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-3}" \
  --threads "${WEB_THREADS:-2}" \
  --timeout "${GUNICORN_TIMEOUT:-120}" \
  --graceful-timeout 30 \
  --access-logfile - \
  --error-logfile -

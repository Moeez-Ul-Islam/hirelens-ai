#!/bin/sh
# HireLens backend container entrypoint.
#
# Default (no arguments): serve the API with gunicorn on $PORT.
#   - Vercel container service and Render web service both use this path.
#   - Migrations run under a PostgreSQL advisory lock on startup so a
#     code deploy cannot serve against an old schema. Set
#     DISABLE_AUTO_MIGRATIONS=true only when migrations are run separately.
# With arguments: exec them instead, e.g. the Celery worker command from
# docker-compose / render.yaml:
#   celery -A config worker --loglevel=info
set -eu

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

if [ "${DISABLE_AUTO_MIGRATIONS:-false}" != "true" ]; then
  echo "Applying database migrations..."
  python manage.py migrate_with_lock || echo "WARNING: migrations failed; starting API so health/logs remain available."
fi

exec gunicorn "${DJANGO_WSGI_MODULE:-config.wsgi}:application" \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-3}" \
  --threads "${WEB_THREADS:-2}" \
  --timeout "${GUNICORN_TIMEOUT:-120}" \
  --graceful-timeout 30 \
  --access-logfile - \
  --error-logfile -

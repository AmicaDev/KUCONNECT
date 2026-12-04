#!/usr/bin/env bash
set -o errexit
set -o nounset

if [ "${SKIP_MIGRATIONS:-False}" != "True" ]; then
  USE_DIRECT_DB=True python manage.py migrate --no-input
fi

exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout "${GUNICORN_TIMEOUT:-90}" \
  --access-logfile - \
  --error-logfile -

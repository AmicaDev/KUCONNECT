#!/usr/bin/env bash
set -o errexit
set -o nounset

if [ -d "frontend" ] && command -v npm >/dev/null 2>&1; then
  (cd frontend && npm ci && npm run build)
fi

PYTHON_BIN="python3"
if [ -x ".vercel/python/.venv/bin/python" ]; then
  PYTHON_BIN=".vercel/python/.venv/bin/python"
fi

DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}" \
SECRET_KEY="${SECRET_KEY:-build-only-collectstatic-placeholder-key-1234567890}" \
ALLOWED_HOSTS="${ALLOWED_HOSTS:-.vercel.app}" \
DATABASE_URL="${DATABASE_URL:-postgres://build:build@localhost:5432/build}" \
"$PYTHON_BIN" manage.py collectstatic --no-input

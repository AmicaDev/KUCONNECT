#!/usr/bin/env bash
# Generic build script for Supabase-backed hosting: build frontend, collect static, migrate.
set -o errexit

if [ -d "frontend" ] && command -v npm >/dev/null 2>&1; then
  (cd frontend && npm ci && npm run build)
fi

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --no-input
USE_DIRECT_DB=True python manage.py migrate --no-input

# ---- Stage 1: Build React 18 + Vite frontend bundle ----
FROM node:20-alpine AS frontend-builder

WORKDIR /src/frontend/messenger-app
COPY frontend/messenger-app/package*.json ./
RUN npm ci
COPY frontend/messenger-app/ ./
RUN npm run build

# ---- Stage 2: Production Django + Gunicorn runtime (Supabase PostgreSQL + Storage) ----
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .
COPY --from=frontend-builder /src/frontend/messenger-dist ./frontend/messenger-dist

RUN chmod +x ./scripts/start.sh ./build.sh && \
    SECRET_KEY=build-only-collectstatic \
    ALLOWED_HOSTS=localhost \
    DATABASE_URL=postgres://build:build@localhost:5432/build \
    python manage.py collectstatic --no-input && \
    useradd --create-home appuser && chown -R appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/v1/health/', timeout=4)"

CMD ["./scripts/start.sh"]

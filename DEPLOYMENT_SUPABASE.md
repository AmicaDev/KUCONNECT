# Deploying KU Connect with Supabase & Docker / Container Hosting

This repository is configured to run Django + Gunicorn + the compiled React 18 / Vite frontend (`frontend/dist`) against **Supabase PostgreSQL** and **Supabase S3-Compatible Storage** (with no Render dependencies).

---

## 1. Initialize Supabase Project & Storage

1. Create a new project in [Supabase](https://supabase.com/dashboard).
2. Open **SQL Editor** in your Supabase project and run [`supabase/setup.sql`](supabase/setup.sql) to enable extensions (`pg_trgm`, `uuid-ossp`) and create the public `ku-connect-media` bucket.
3. Gather your **Supabase PostgreSQL** URLs under **Connect -> Connection String**:
   - **Session Pooler (`:5432`)** *(recommended for Django)*:
     `postgresql://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-<REGION>.pooler.supabase.com:5432/postgres?sslmode=require`
   - **Transaction Pooler (`:6543`)** *(optional for high-concurrency serverless/workers)*:
     Set `SUPABASE_USE_TRANSACTION_POOLER=True` (or `?pgbouncer=true`). `config/settings/base.py` automatically sets `CONN_MAX_AGE=0`, `DISABLE_SERVER_SIDE_CURSORS=True`, and `prepare_threshold=None` for `psycopg` compatibility, and uses `DIRECT_DATABASE_URL` when `USE_DIRECT_DB=True` for migrations.
4. Gather **Supabase Storage S3 Credentials** under **Project Settings -> Storage -> S3 Access Keys**:
   - `SUPABASE_URL=https://<PROJECT_REF>.supabase.co`
   - `SUPABASE_STORAGE_BUCKET=ku-connect-media`
   - `SUPABASE_S3_ENDPOINT_URL=https://<PROJECT_REF>.supabase.co/storage/v1/s3`
   - `SUPABASE_S3_REGION=<REGION>`
   - `SUPABASE_S3_ACCESS_KEY_ID=<S3_KEY_ID>`
   - `SUPABASE_S3_SECRET_ACCESS_KEY=<S3_SECRET>`

---

## 2. Configure Production Environment

Copy `.env.example` to `.env.production` (or inject variables into your container host such as Railway, Fly.io, DigitalOcean App Platform, Cloud Run, or VPS):

- Set `DJANGO_SETTINGS_MODULE=config.settings.prod`
- Generate a strong `SECRET_KEY` (e.g. `python -c "import secrets; print(secrets.token_urlsafe(64))"`)
- Set `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, and `FRONTEND_URL` to your production domain(s)
- Set `DATABASE_URL`, `DIRECT_DATABASE_URL`, and `DB_SSLMODE=require`
- Set `GEMINI_API_KEY` / `GEMINI_MODEL` and SMTP email credentials (`EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`)

---

## 3. Deploy with Docker Compose (VPS / Cloud VM)

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

The multi-stage `Dockerfile`:
1. Compiles the React/Vite app (`frontend/` -> `frontend/dist`).
2. Installs Python dependencies (`requirements.txt`), collects Django static files via WhiteNoise, runs `USE_DIRECT_DB=True python manage.py migrate --no-input` in `scripts/start.sh`, and starts Gunicorn on `PORT=8000`.

### Platform Hosting (Vercel Single Project / Railway / Fly.io)

- **Vercel (single full-stack project):** Root `vercel.json` runs `scripts/vercel_build.sh` (compiling `frontend/` -> `frontend/dist/` and collecting static files) so one Vercel project serves both the unified React frontend (Chatbot, Messenger, Quizzes, Admin) and Django REST API.
- **Dockerfile platforms (Fly.io, Railway, Cloud Run):** Deploy directly using root `Dockerfile`.
- **Procfile / Buildpack platforms:** `build.sh` builds the React frontend, collects static files, and migrates; `Procfile` declares `release` and `web` processes.

---

## 4. One-Time Post-Deploy Seeding & Health Check

Run inside your production container or with production environment loaded:

```bash
USE_DIRECT_DB=True python manage.py migrate --no-input
python manage.py seed_official_ku_knowledge
python manage.py seed_cs_quizzes
python manage.py createsuperuser
```

Verify liveness and Supabase database connectivity:

```bash
curl -fsS https://your-domain.com/api/v1/health/
# Expected: {"status":"ok","version":"...","database":"ok","cache":"ok"}
```

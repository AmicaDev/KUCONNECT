"""Base settings shared by every environment. Secrets come from the environment only."""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    environ.Env.read_env(_env_file)

# ---------------------------------------------------------------- core
SECRET_KEY = env("SECRET_KEY", default="")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
for _host_var in ("APP_HOST", "RAILWAY_PUBLIC_DOMAIN"):
    _extra_host = env(_host_var, default="").strip()
    if _extra_host and _extra_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_extra_host)
_fly_app = env("FLY_APP_NAME", default="").strip()
if _fly_app:
    _fly_host = f"{_fly_app}.fly.dev"
    if _fly_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_fly_host)

_vercel_hosts = []
for _vercel_var in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
    _raw_host = env(_vercel_var, default="").strip()
    if _raw_host:
        _clean_host = _raw_host.replace("https://", "").replace("http://", "").rstrip("/")
        if _clean_host and _clean_host not in _vercel_hosts:
            _vercel_hosts.append(_clean_host)
        if _clean_host and _clean_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_clean_host)

APP_VERSION = env("APP_VERSION", default=env("GIT_COMMIT", default="dev"))[:12]
DJANGO_ADMIN_URL = env("DJANGO_ADMIN_URL", default="django-admin/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # third party
    "rest_framework",
    "corsheaders",
    # local
    "apps.core",
    "apps.accounts",
    "apps.knowledge_base",
    "apps.chatbot",
    "apps.conversations",
    "apps.support",
    "apps.analytics",
    "apps.notifications",
    "apps.student_services",
    "apps.programmes",
    "apps.messaging",
    "apps.groups",
    "apps.quizzes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.middleware.RequestIDMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.UserPresenceMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ---------------------------------------------------------------- database / cache (Supabase PostgreSQL ready)
_direct_candidates = ("DIRECT_DATABASE_URL", "POSTGRES_URL_NON_POOLING", "DATABASE_URL", "POSTGRES_URL")
_runtime_candidates = ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DIRECT_DATABASE_URL")
_candidates = _direct_candidates if env.bool("USE_DIRECT_DB", default=False) else _runtime_candidates
_db_var = next((k for k in _candidates if env(k, default="").strip()), "DATABASE_URL")

DATABASES = {
    "default": env.db(
        _db_var, default="postgres://postgres:postgres@localhost:5432/kuconnect"
    )
}
_db_cfg = DATABASES["default"]
_override_db_password = env("DB_PASSWORD", default="")
if _override_db_password:
    _db_cfg["PASSWORD"] = _override_db_password
_db_opts = dict(_db_cfg.get("OPTIONS") or {})
_had_pgbouncer = bool(_db_opts.pop("pgbouncer", None))
for _non_libpq_opt in ("supa", "connection_limit", "pool_timeout", "schema"):
    _db_opts.pop(_non_libpq_opt, None)

_is_postgres = "postgresql" in (_db_cfg.get("ENGINE") or "")
_db_host = (_db_cfg.get("HOST") or "").lower()
_is_supabase = ("supabase.co" in _db_host) or ("supabase.com" in _db_host)
_is_tx_pooler = (
    env.bool("SUPABASE_USE_TRANSACTION_POOLER", default=False)
    or str(_db_cfg.get("PORT", "")) == "6543"
    or _had_pgbouncer
    or bool(env("VERCEL", default=""))
)
if _is_postgres:
    _db_opts.setdefault("connect_timeout", env.int("DB_CONNECT_TIMEOUT", default=10))
if _is_supabase or env("DB_SSLMODE", default=""):
    _db_opts.setdefault("sslmode", env("DB_SSLMODE", default="require"))
if _is_tx_pooler:
    _db_cfg["CONN_MAX_AGE"] = 0
    _db_cfg["DISABLE_SERVER_SIDE_CURSORS"] = True
    if _is_postgres:
        _db_opts["prepare_threshold"] = None
else:
    _db_cfg["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
if _db_opts:
    _db_cfg["OPTIONS"] = _db_opts
else:
    _db_cfg.pop("OPTIONS", None)
_db_cfg["CONN_HEALTH_CHECKS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "kuconnect",
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# ---------------------------------------------------------------- auth
AUTH_USER_MODEL = "accounts.User"

try:
    import argon2  # noqa: F401

    PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.Argon2PasswordHasher",
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    ]
except ImportError:
    PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    ]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# The browser reaches the API through the Vercel rewrite, so cookies are first-party.
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
for _v_host in _vercel_hosts:
    _v_origin = f"https://{_v_host}"
    if _v_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_v_origin)

# CORS is only needed for local development and Vercel preview deployments.
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# ---------------------------------------------------------------- accounts
FRONTEND_URL = env("FRONTEND_URL", default="http://127.0.0.1:8000")
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", default="")
EMAIL_VERIFICATION_REQUIRED = env.bool("EMAIL_VERIFICATION_REQUIRED", default=True)
LOGIN_MAX_ATTEMPTS = env.int("LOGIN_MAX_ATTEMPTS", default=5)
LOGIN_LOCKOUT_SECONDS = env.int("LOGIN_LOCKOUT_SECONDS", default=900)
# Number of trusted proxies in front of Django (see apps/core/net.py). Keep 0 until verified.
NUM_PROXIES = env.int("NUM_PROXIES", default=0)
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=60 * 60 * 24 * 7)

# ---------------------------------------------------------------- AI
# "none" means verified-answers-only until a provider key is configured. Secrets stay in the environment.
AI_PROVIDER = env("AI_PROVIDER", default="none")
AI_TIMEOUT_SECONDS = env.float("AI_TIMEOUT_SECONDS", default=20.0)
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
OPENAI_MODEL = env("OPENAI_MODEL", default="")
# Point this at any OpenAI-compatible server to use a local or alternative model.
OPENAI_BASE_URL = env("OPENAI_BASE_URL", default="https://api.openai.com/v1")
OPENAI_SUPPORTS_TEMPERATURE = env.bool("OPENAI_SUPPORTS_TEMPERATURE", default=True)
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="")
GEMINI_BASE_URL = env("GEMINI_BASE_URL", default="https://generativelanguage.googleapis.com/v1beta")
CHAT_MAX_MESSAGE_CHARS = env.int("CHAT_MAX_MESSAGE_CHARS", default=1000)

# ---------------------------------------------------------------- knowledge base
# Two-person rule: whoever last edited the wording cannot verify it. Keep True in production.
KNOWLEDGE_REQUIRE_SEPARATE_VERIFIER = env.bool("KNOWLEDGE_REQUIRE_SEPARATE_VERIFIER", default=True)
# Demo records (seed data) are visible to the public AI only when this is True. Always False in prod.
KNOWLEDGE_ALLOW_DEMO = env.bool("KNOWLEDGE_ALLOW_DEMO", default=False)

# ---------------------------------------------------------------- university links
UNIVERSITY_WEBSITE_URL = env("UNIVERSITY_WEBSITE_URL", default="https://www.ku.ac.ug")
STUDENT_PORTAL_URL = env("STUDENT_PORTAL_URL", default="https://eportal.ku.ac.ug")

# ---------------------------------------------------------------- support tickets
SUPPORT_NOTIFY_EMAIL = env("SUPPORT_NOTIFY_EMAIL", default="")  # used when a department has no email or members
TICKET_AUTO_CLOSE_DAYS = env.int("TICKET_AUTO_CLOSE_DAYS", default=7)

# ---------------------------------------------------------------- i18n
LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Kampala"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------- static / media
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# ---------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.CsrfEnforcedSessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["apps.core.renderers.EnvelopeJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "apps.accounts.throttling.RoleAwareUserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="60/min"),
        "user": env("THROTTLE_USER", default="240/min"),
        "admin": env("THROTTLE_ADMIN", default="600/min"),
        "poll": env("THROTTLE_POLL", default="600/min"),
        # Per IP. Campus networks share IPs, so keep this generous; lockout handles guessing.
        "auth": env("THROTTLE_AUTH", default="30/min"),
        "ticket": env("THROTTLE_TICKET", default="10/hour"),       # per signed-in user or guest session
        "ticket_ip": env("THROTTLE_TICKET_IP", default="60/hour"),
        "chat": env("THROTTLE_CHAT", default="30/min"),          # per signed-in user or guest session
        "chat_ip": env("THROTTLE_CHAT_IP", default="240/min"),   # per IP, generous for shared campus networks
    },
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

# ---------------------------------------------------------------- celery
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TIME_LIMIT = 300
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# ---------------------------------------------------------------- email
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="KU Connect <no-reply@example.com>")

# ---------------------------------------------------------------- logging
LOG_LEVEL = env("LOG_LEVEL", default="INFO")
_logger = {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False}
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {"()": "apps.core.log_utils.RequestIDFilter"},
        "redact": {"()": "apps.core.log_utils.RedactFilter"},
    },
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s rid=%(request_id)s %(message)s"
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
            "filters": ["request_id", "redact"],
        },
    },
    # Separate logger namespaces; the hosting platform aggregates stdout.
    "loggers": {
        "ku.app": _logger,
        "ku.security": _logger,
        "ku.ai": _logger,
        "ku.api": _logger,
        "ku.errors": _logger,
        "django.security": _logger,
        "django.request": _logger,
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
}

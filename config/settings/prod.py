import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import ALLOWED_HOSTS, DATABASES, SECRET_KEY, env

DEBUG = False
KNOWLEDGE_ALLOW_DEMO = False  # demo content never reaches production answers

# Fail fast on unsafe production configuration.
if not SECRET_KEY or SECRET_KEY in {"change-me", "dev-only-insecure-key-never-use-in-production"}:
    raise ImproperlyConfigured("SECRET_KEY must be set to a strong, unique value.")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS must be set.")
if not any(
    os.environ.get(k)
    for k in ("DATABASE_URL", "DIRECT_DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL")
):
    raise ImproperlyConfigured("DATABASE_URL (Supabase PostgreSQL) must be set.")

# Require TLS for production database connections (Supabase PostgreSQL).
DATABASES["default"].setdefault("OPTIONS", {}).setdefault(
    "sslmode", env("DB_SSLMODE", default="require")
)

# Hosting reverse proxy terminates TLS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]  # platform health checks
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Start low, raise to 31536000 once HTTPS is confirmed working everywhere.
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Media storage: use Supabase S3-compatible object storage when configured; else local filesystem.
_supabase_bucket = env("SUPABASE_STORAGE_BUCKET", default="")
_supabase_s3_endpoint = env("SUPABASE_S3_ENDPOINT_URL", default="")
_supabase_s3_key = env("SUPABASE_S3_ACCESS_KEY_ID", default="")
_supabase_s3_secret = env("SUPABASE_S3_SECRET_ACCESS_KEY", default="")
_supabase_url = env("SUPABASE_URL", default="").rstrip("/")

if _supabase_bucket and _supabase_s3_endpoint and _supabase_s3_key and _supabase_s3_secret:
    _s3_options = {
        "bucket_name": _supabase_bucket,
        "endpoint_url": _supabase_s3_endpoint,
        "access_key": _supabase_s3_key,
        "secret_key": _supabase_s3_secret,
        "region_name": env("SUPABASE_S3_REGION", default="us-east-1"),
        "addressing_style": "path",
        "file_overwrite": False,
        "default_acl": None,
        "querystring_auth": not env.bool("SUPABASE_STORAGE_PUBLIC", default=True),
    }
    if _supabase_url and env.bool("SUPABASE_STORAGE_PUBLIC", default=True):
        _domain_host = _supabase_url.replace("https://", "").replace("http://", "")
        _s3_options["custom_domain"] = f"{_domain_host}/storage/v1/object/public/{_supabase_bucket}"
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": _s3_options},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

_sentry_dsn = env("SENTRY_DSN", default="")
if _sentry_dsn:
    import sentry_sdk

    sentry_sdk.init(dsn=_sentry_dsn, send_default_pii=False, traces_sample_rate=0.0)

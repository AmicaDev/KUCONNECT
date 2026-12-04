import importlib

import pytest
from django.core.exceptions import ImproperlyConfigured


def _load_prod(monkeypatch, **env):
    for key in (
        "SECRET_KEY",
        "ALLOWED_HOSTS",
        "DATABASE_URL",
        "DIRECT_DATABASE_URL",
        "POSTGRES_URL",
        "POSTGRES_PRISMA_URL",
        "POSTGRES_URL_NON_POOLING",
        "APP_HOST",
        "RAILWAY_PUBLIC_DOMAIN",
        "FLY_APP_NAME",
        "VERCEL_URL",
        "VERCEL_PROJECT_PRODUCTION_URL",
        "VERCEL_BRANCH_URL",
        "RENDER_EXTERNAL_HOSTNAME",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import config.settings.base as base
    import config.settings.prod as prod

    importlib.reload(base)
    return importlib.reload(prod)


def test_prod_rejects_missing_or_default_secret_key(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load_prod(monkeypatch, SECRET_KEY="change-me", ALLOWED_HOSTS="x.test",
                   DATABASE_URL="postgres://u:p@h/db")


def test_prod_requires_allowed_hosts_and_database(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load_prod(monkeypatch, SECRET_KEY="s" * 50, DATABASE_URL="postgres://u:p@h/db")
    with pytest.raises(ImproperlyConfigured):
        _load_prod(monkeypatch, SECRET_KEY="s" * 50, ALLOWED_HOSTS="x.test")


def test_prod_secure_defaults(monkeypatch):
    prod = _load_prod(monkeypatch, SECRET_KEY="s" * 50, ALLOWED_HOSTS="x.test",
                      DATABASE_URL="postgres://u:p@h/db")
    assert prod.DEBUG is False
    assert prod.KNOWLEDGE_ALLOW_DEMO is False
    assert prod.SESSION_COOKIE_SECURE and prod.CSRF_COOKIE_SECURE
    assert prod.SECURE_SSL_REDIRECT and prod.SECURE_CONTENT_TYPE_NOSNIFF
    assert prod.X_FRAME_OPTIONS == "DENY"
    assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")

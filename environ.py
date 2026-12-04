"""Fallback drop-in replacement for django-environ when running in environments without it installed."""
import os
import urllib.parse

class Env:
    def __init__(self, **scheme):
        self.scheme = scheme

    @classmethod
    def read_env(cls, env_file=None):
        if not env_file or not os.path.exists(env_file):
            return
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("'\""))
        except Exception:
            pass

    def __call__(self, var, cast=None, default=None):
        val = os.environ.get(var, default)
        if val is None:
            return default
        if cast:
            try:
                return cast(val)
            except Exception:
                return default
        return val

    def bool(self, var, default=False):
        val = os.environ.get(var)
        if val is None:
            return default
        return str(val).lower() in ("true", "1", "yes", "t", "y")

    def int(self, var, default=0):
        val = os.environ.get(var)
        if val is None:
            return default
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    def float(self, var, default=0.0):
        val = os.environ.get(var)
        if val is None:
            return default
        try:
            return float(val)
        except (ValueError, TypeError):
            return default

    def list(self, var, cast=None, default=None):
        val = os.environ.get(var)
        if val is None:
            return default if default is not None else []
        if isinstance(val, list):
            return val
        items = [x.strip() for x in str(val).split(",") if x.strip()]
        if cast:
            items = [cast(x) for x in items]
        return items

    def db(self, var="DATABASE_URL", default="sqlite:///db.sqlite3"):
        url = os.environ.get(var, default)
        if not url:
            url = default
        if url.startswith("sqlite"):
            path = url.replace("sqlite:///", "").replace("sqlite://", "")
            return {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": path or ":memory:",
            }
        parsed = urllib.parse.urlparse(url)
        engine = "django.db.backends.postgresql"
        if parsed.scheme in ("postgres", "postgresql", "psql"):
            engine = "django.db.backends.postgresql"
        options = {}
        for k, vals in urllib.parse.parse_qs(parsed.query).items():
            if vals:
                options[k] = vals[-1]
        cfg = {
            "ENGINE": engine,
            "NAME": urllib.parse.unquote(parsed.path.lstrip("/")),
            "USER": urllib.parse.unquote(parsed.username or ""),
            "PASSWORD": urllib.parse.unquote(parsed.password or ""),
            "HOST": parsed.hostname or "",
            "PORT": parsed.port or "",
        }
        if options:
            cfg["OPTIONS"] = options
        return cfg

from apps.core.net import client_ip

from .models import AuditLog

_SENSITIVE = ("password", "secret", "token", "key", "authorization", "cookie")


def _clean(data: dict | None) -> dict:
    if not data:
        return {}
    return {
        key: "[REDACTED]" if any(s in key.lower() for s in _SENSITIVE) else value
        for key, value in data.items()
    }


def record(action, *, actor=None, obj=None, previous=None, new=None, reason="", request=None):
    """Write an audit entry. Values must be JSON-serialisable; sensitive keys are masked."""
    return AuditLog.objects.create(
        actor=actor if actor is not None and getattr(actor, "is_authenticated", False) else None,
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        previous=_clean(previous),
        new=_clean(new),
        reason=reason[:255],
        ip_address=client_ip(request) if request is not None else None,
    )

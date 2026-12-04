"""Brute-force protection. Failures are counted per (identifier, IP) so an attacker cannot
lock a victim out from another address; the per-IP auth throttle covers distributed guessing."""
import hashlib

from django.conf import settings
from django.core.cache import cache


def _key(identifier: str, ip: str | None) -> str:
    digest = hashlib.sha256(f"{identifier.strip().lower()}|{ip or ''}".encode()).hexdigest()
    return f"login-fail:{digest}"


def is_locked(identifier: str, ip: str | None) -> bool:
    return cache.get(_key(identifier, ip), 0) >= settings.LOGIN_MAX_ATTEMPTS


def register_failure(identifier: str, ip: str | None) -> None:
    key = _key(identifier, ip)
    cache.add(key, 0, settings.LOGIN_LOCKOUT_SECONDS)
    try:
        cache.incr(key)
    except ValueError:  # key expired between add and incr
        cache.set(key, 1, settings.LOGIN_LOCKOUT_SECONDS)


def clear(identifier: str, ip: str | None) -> None:
    cache.delete(_key(identifier, ip))

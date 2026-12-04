from django.core.cache import cache
from django.utils import timezone

from .models import StudentProfile

ONLINE_WINDOW_SECONDS = 90
DB_THROTTLE_SECONDS = 30


def _cache_key(user_id: int) -> str:
    return f"presence:user:{user_id}"


def _db_key(user_id: int) -> str:
    return f"presence:db:{user_id}"


def mark_online(user, *, force_db: bool = False) -> None:
    if not user or not getattr(user, "is_authenticated", False):
        return
    now = timezone.now()
    cache.set(_cache_key(user.id), now.isoformat(), timeout=ONLINE_WINDOW_SECONDS)
    if force_db or not cache.get(_db_key(user.id)):
        updated = StudentProfile.objects.filter(user_id=user.id).update(
            availability_status="ONLINE", last_seen=now
        )
        if updated == 0:
            StudentProfile.objects.get_or_create(
                user_id=user.id,
                defaults={"availability_status": "ONLINE", "last_seen": now},
            )
        cache.set(_db_key(user.id), 1, timeout=DB_THROTTLE_SECONDS)


def mark_offline(user) -> None:
    if not user or not getattr(user, "pk", None):
        return
    cache.delete(_cache_key(user.id))
    cache.delete(_db_key(user.id))
    StudentProfile.objects.filter(user_id=user.id).update(availability_status="OFFLINE")


def is_user_online(user, profile=None) -> bool:
    if not user or not getattr(user, "pk", None):
        return False
    if cache.get(_cache_key(user.id)):
        return True
    prof = profile if profile is not None else getattr(user, "student_profile", None)
    if prof and prof.availability_status == "ONLINE" and prof.last_seen:
        return (timezone.now() - prof.last_seen).total_seconds() <= ONLINE_WINDOW_SECONDS
    return False


def get_presence_status(user, profile=None) -> str:
    return "ONLINE" if is_user_online(user, profile=profile) else "OFFLINE"

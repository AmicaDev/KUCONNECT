"""Workflow rules for knowledge records. Every write goes through here (API, admin, CSV)."""
import logging

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts import audit, roles

from .models import FAQ, KnowledgeArticle, KnowledgeGap, KnowledgeVersion, Status
from .text import contains_placeholder

logger = logging.getLogger("ku.app")

LIVE_STATUSES = {Status.VERIFIED, Status.PUBLISHED, Status.EXPIRED}
ALL_STATUSES = set(Status.values)

# action -> (allowed current statuses, resulting status)
TRANSITIONS = {
    "submit": ({Status.DRAFT}, Status.PENDING_REVIEW),
    "reject": ({Status.PENDING_REVIEW}, Status.DRAFT),
    "verify": ({Status.PENDING_REVIEW}, Status.VERIFIED),
    "publish": ({Status.VERIFIED}, Status.PUBLISHED),
    "unpublish": ({Status.PUBLISHED}, Status.VERIFIED),
    "reopen": ({Status.EXPIRED}, Status.PENDING_REVIEW),
    "archive": (ALL_STATUSES - {Status.ARCHIVED}, Status.ARCHIVED),
    "restore": ({Status.ARCHIVED}, Status.DRAFT),
}

# Set only by the workflow. Anything a client sends for these is discarded.
PROTECTED_FIELDS = ("status", "verified_by_id", "verified_date", "published_at", "version",
                    "public_id", "created_by_id", "content_edited_by_id", "is_demo")


def _require_manager(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False) \
            or actor.role not in roles.KNOWLEDGE_ROLES:
        raise PermissionDenied("Only knowledge managers can do this.")


def _check_duplicate(record) -> None:
    if isinstance(record, FAQ) and record.status != Status.ARCHIVED:
        clash = FAQ.objects.filter(
            language=record.language, question_normalized=record.question_normalized
        ).exclude(status=Status.ARCHIVED)
        if record.pk:
            clash = clash.exclude(pk=record.pk)
        if clash.exists():
            raise ValidationError({"question": ["A FAQ with this question already exists in this language."]})


def _snapshot(record, actor, note: str) -> None:
    KnowledgeVersion.objects.create(
        content_type=ContentType.objects.get_for_model(type(record)),
        object_id=record.pk,
        version=record.version,
        snapshot=record.snapshot(),
        changed_by=actor if getattr(actor, "is_authenticated", False) else None,
        change_note=note[:255],
    )


def _clear_verification(record) -> None:
    record.verified_by = None
    record.verified_date = None
    record.published_at = None


def save_record(record, actor, note: str = ""):
    """Create or update a record.

    New records always start as DRAFT. Changing the content of verified, published or expired
    records sends them back to PENDING_REVIEW, so unreviewed text is never served.
    """
    _require_manager(actor)
    try:
        with transaction.atomic():
            record.prepare()
            creating = record.pk is None
            original = None
            if creating:
                record.status = Status.DRAFT
                record.version = 1
                record.is_demo = False
                record.created_by = actor
                record.content_edited_by = actor
                _clear_verification(record)
                content_changed = True
            else:
                original = type(record).objects.select_for_update().get(pk=record.pk)
                for name in PROTECTED_FIELDS:
                    setattr(record, name, getattr(original, name))
                content_changed = any(
                    getattr(original, f) != getattr(record, f) for f in record.CONTENT_FIELDS
                )
                if content_changed:
                    record.content_edited_by = actor
                    record.version = original.version + 1
                    if original.status in LIVE_STATUSES:
                        record.status = Status.PENDING_REVIEW
                        _clear_verification(record)
            record.updated_by = actor
            _check_duplicate(record)
            record.save()
            if content_changed:
                _snapshot(record, actor, note)
            audit.record(
                "knowledge.created" if creating else "knowledge.updated",
                actor=actor, obj=record,
                previous=None if creating else {"version": original.version, "status": original.status},
                new={"version": record.version, "status": record.status},
                reason=note,
            )
    except IntegrityError as exc:  # concurrent duplicate caught by the database
        raise ValidationError({"question": ["This record conflicts with an existing one."]}) from exc
    return record


def transition(record, action: str, actor, *, reason: str = "", review_date=None):
    """Move a record through the review workflow. Returns the refreshed record."""
    _require_manager(actor)
    rule = TRANSITIONS.get(action)
    if rule is None:
        raise ValidationError({"action": ["Unknown action."]})
    allowed_from, target = rule
    reason = (reason or "").strip()

    with transaction.atomic():
        record = type(record).objects.select_for_update().get(pk=record.pk)
        previous = record.status
        if previous not in allowed_from:
            raise ValidationError(
                {"action": [f"Cannot {action} a record that is {record.get_status_display().lower()}."]}
            )
        today = timezone.localdate()

        if action == "reject" and not reason:
            raise ValidationError({"reason": ["Give a reason so the author knows what to fix."]})
        if action in ("verify", "publish"):
            if review_date is not None:
                record.review_date = review_date
            if contains_placeholder(*record.text_values()):
                raise ValidationError(
                    {"action": ["Remove unfilled [placeholder] text before verifying or publishing."]}
                )
        if action == "verify":
            if (settings.KNOWLEDGE_REQUIRE_SEPARATE_VERIFIER
                    and record.content_edited_by_id is not None
                    and record.content_edited_by_id == actor.pk):
                raise ValidationError(
                    {"action": ["You last edited this content, so a different knowledge manager must verify it."]}
                )
            record.verified_by = actor
            record.verified_date = today
        elif action == "publish":
            if record.review_date is None or record.review_date < today:
                raise ValidationError({"review_date": ["Set a review date in the future before publishing."]})
            record.published_at = timezone.now()
        elif action in ("unpublish", "archive"):
            record.published_at = None
        elif action in ("reopen", "restore"):
            _clear_verification(record)

        record.status = target
        record.updated_by = actor
        _check_duplicate(record)
        record.save()
        if action == "publish" and isinstance(record, FAQ):
            KnowledgeGap.objects.filter(resolved_faq=record).exclude(
                status=KnowledgeGap.GapStatus.IGNORED
            ).update(status=KnowledgeGap.GapStatus.RESOLVED)
        audit.record(
            "knowledge.status_changed", actor=actor, obj=record,
            previous={"status": previous}, new={"status": target}, reason=reason,
        )
    return record


def delete_record(record, actor) -> None:
    _require_manager(actor)
    if record.status not in (Status.DRAFT, Status.ARCHIVED):
        raise ValidationError({"status": ["Only draft or archived records can be deleted. Archive it instead."]})
    with transaction.atomic():
        KnowledgeVersion.objects.filter(
            content_type=ContentType.objects.get_for_model(type(record)), object_id=record.pk
        ).delete()
        audit.record("knowledge.deleted", actor=actor, obj=record,
                     previous={"title": record.display_title, "status": record.status})
        record.delete()


def expire_overdue(on=None) -> int:
    """Move verified or published records whose review date has passed to EXPIRED.

    Public queries also filter on review_date, so correctness does not depend on this running.
    """
    today = on or timezone.localdate()
    count = 0
    for model in (FAQ, KnowledgeArticle):
        with transaction.atomic():
            stale = model.objects.select_for_update().filter(
                status__in=[Status.VERIFIED, Status.PUBLISHED], review_date__lt=today
            )
            for record in stale:
                previous = record.status
                record.status = Status.EXPIRED
                record.published_at = None
                record.save(update_fields=["status", "published_at", "updated_at"])
                audit.record("knowledge.status_changed", actor=None, obj=record,
                             previous={"status": previous}, new={"status": Status.EXPIRED},
                             reason="Review date passed")
                count += 1
    if count:
        logger.info("Expired %s knowledge records", count)
    return count

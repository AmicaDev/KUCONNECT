"""Knowledge gaps: questions verified knowledge could not answer, collected so administrators can fill them."""
import re

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts import audit, roles
from apps.core.privacy import redact_personal

from . import services
from .models import FAQ, Category, KnowledgeGap
from .text import normalize_text

GAP = KnowledgeGap.GapStatus

CATEGORY_KEYWORDS = {
    "fees": {"fee", "fees", "tuition", "pay", "payment", "paying", "cost", "price", "balance", "receipt", "bursar", "ada", "malipo"},
    "admissions": {"apply", "application", "admission", "admissions", "intake", "requirements", "requirement", "enrol", "enroll", "deadline"},
    "programmes": {"programme", "program", "course", "courses", "degree", "diploma", "certificate", "faculty", "department"},
    "accommodation": {"hostel", "hostels", "accommodation", "room", "housing", "bweni"},
    "academics": {"semester", "exam", "exams", "timetable", "calendar", "results", "registration", "graduation", "marks"},
    "ict": {"portal", "password", "login", "wifi", "internet", "email", "eportal", "computer"},
    "library": {"library", "book", "books", "borrow", "journal", "maktaba"},
    "scholarships": {"scholarship", "scholarships", "bursary", "sponsor", "funding"},
    "campus": {"campus", "location", "where", "directions", "map", "address"},
    "student-affairs": {"complaint", "welfare", "guild", "club", "clubs", "counselling", "id"},
}


def suggest_category(text: str) -> str:
    """The category whose keywords the question uses most, or '' when nothing stands out."""
    words = set(re.findall(r"[a-z]+", (text or "").lower()))
    scores = {slug: len(words & keys) for slug, keys in CATEGORY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else ""


def record_gap(question: str, language: str, score: float | None = None):
    """Count one more time that this question could not be answered. Returns the gap, or None if unusable."""
    clean = redact_personal(question).strip()[:500]
    normalized = normalize_text(clean)
    if len(normalized) < 3:
        return None
    now = timezone.now()
    with transaction.atomic():
        gap, created = KnowledgeGap.objects.select_for_update().get_or_create(
            language=language, normalized=normalized,
            defaults={"question": clean, "category_hint": suggest_category(re.sub(r"\[[^\]]*\]", " ", clean)), "first_asked": now,
                      "last_asked": now, "avg_confidence": score or 0.0},
        )
        if not created:
            if score is not None:
                gap.avg_confidence = (gap.avg_confidence * gap.occurrences + score) / (gap.occurrences + 1)
            gap.occurrences += 1
            gap.last_asked = now
            if gap.status == GAP.RESOLVED:  # it came back, so the fix did not cover it
                gap.status = GAP.NEW
            gap.save(update_fields=["avg_confidence", "occurrences", "last_asked", "status", "updated_at"])
    return gap


def note_answered(question: str, language: str) -> None:
    """If this question was a known gap and is now answered, record that."""
    normalized = normalize_text(redact_personal(question))
    if normalized:
        from django.db.models import F

        KnowledgeGap.objects.filter(language=language, normalized=normalized).update(answered=F("answered") + 1)


def _require_manager(actor):
    if actor is None or actor.role not in roles.KNOWLEDGE_ROLES:
        raise PermissionDenied("Only knowledge managers can do this.")


def set_status(gap, status: str, actor, notes: str | None = None):
    _require_manager(actor)
    if status not in GAP.values:
        raise ValidationError({"status": ["Unknown status."]})
    previous = gap.status
    gap.status, gap.reviewed_by = status, actor
    if notes is not None:
        gap.notes = notes[:2000]
    gap.save(update_fields=["status", "reviewed_by", "notes", "updated_at"])
    audit.record("knowledge.gap_status_changed", actor=actor, obj=gap, previous={"status": previous},
                 new={"status": status})
    return gap


def create_faq_from_gap(gap, actor, category_slug: str | None = None):
    """Draft a FAQ for this question. The answer is a placeholder, so it cannot be published until written.

    If a FAQ with the same question already exists it is linked instead of duplicated.
    """
    _require_manager(actor)
    existing = FAQ.objects.filter(language=gap.language, question_normalized=gap.normalized).exclude(
        status="ARCHIVED").first()
    if existing is None:
        slug = category_slug or gap.category_hint or "general"
        category = Category.objects.filter(slug=slug, is_active=True).first() or \
            Category.objects.get_or_create(name="General")[0]
        existing = services.save_record(
            FAQ(question=gap.question, answer="[VERIFIED ANSWER]", category=category, language=gap.language),
            actor, note=f"Drafted from knowledge gap asked {gap.occurrences} time(s)")
    gap.resolved_faq, gap.status, gap.reviewed_by = existing, GAP.UNDER_REVIEW, actor
    gap.save(update_fields=["resolved_faq", "status", "reviewed_by", "updated_at"])
    audit.record("knowledge.gap_faq_created", actor=actor, obj=gap, new={"faq_status": existing.status})
    return existing

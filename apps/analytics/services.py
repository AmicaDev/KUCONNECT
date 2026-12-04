"""Dashboard numbers. Every figure is a query over real records; nothing is estimated or stored twice.

Privacy: only counts, rates and record titles are returned. Message text and people are never exposed.
"""
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import ExtractHour, TruncDate
from django.utils import timezone

from apps.chatbot.models import AIProviderLog
from apps.conversations.models import ChatMessage, ChatSession, Feedback
from apps.knowledge_base.models import FAQ, KnowledgeArticle, KnowledgeGap, Status
from apps.support.models import SupportTicket

CACHE_SECONDS = 60
USER, ASSISTANT = ChatMessage.Sender.USER, ChatMessage.Sender.ASSISTANT
OPEN_TICKET = [SupportTicket.Status.OPEN, SupportTicket.Status.IN_PROGRESS, SupportTicket.Status.WAITING_FOR_STUDENT]

DEFINITIONS = {
    "resolution_rate": "Share of question answers that came from verified records. Not confirmed by the person.",
    "helpful_rate": "Thumbs up divided by all thumbs up and down.",
    "escalation_rate": "Share of answers and hand-over requests where the assistant offered to contact support.",
    "unanswered": "Answers where support from verified records was low or very low.",
    "avg_support_score": "Average relative support score of answers; not a probability of being correct.",
    "avg_response_seconds": "Time from a question to its answer.",
}


def cached(name):
    def wrap(fn):
        def inner(days=30):
            key = f"analytics:{name}:{days}"
            value = cache.get(key)
            if value is None:
                value = fn(days)
                cache.set(key, value, CACHE_SECONDS)
            return value
        inner.__name__ = fn.__name__
        return inner
    return wrap


def period_start(days: int):
    midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight - timedelta(days=days - 1)


def _rate(part, whole):
    return round(part / whole, 4) if whole else None


def _daily(queryset, field, start, days):
    counts = {row["d"]: row["n"] for row in
              queryset.annotate(d=TruncDate(field)).values("d").annotate(n=Count("id")).order_by("d")}
    first = start.date()
    return [{"date": (first + timedelta(days=i)).isoformat(), "count": counts.get(first + timedelta(days=i), 0)}
            for i in range(days)]


def _response_seconds(assistant_qs):
    asked = ChatMessage.objects.filter(session=OuterRef("session"), sender=USER, id__lt=OuterRef("id")
                                       ).order_by("-id").values("created_at")[:1]
    delta = assistant_qs.filter(regenerated_from__isnull=True).annotate(
        asked=Subquery(asked)).filter(asked__isnull=False).aggregate(
        v=Avg(ExpressionWrapper(F("created_at") - F("asked"), output_field=DurationField())))["v"]
    return round(delta.total_seconds(), 2) if delta else None


@cached("overview")
def overview(days=30):
    start, today = period_start(days), period_start(1)
    messages = ChatMessage.objects.filter(created_at__gte=start)
    questions = messages.filter(sender=USER)
    answers = messages.filter(sender=ASSISTANT, superseded=False)
    attempts = answers.filter(intent="enquiry").exclude(band="")
    answered = attempts.filter(grounded=True)
    unanswered = attempts.filter(band__in=["low", "very_low"])
    support_turns = answers.filter(intent__in=["enquiry", "escalate"])
    feedback = Feedback.objects.filter(created_at__gte=start)
    up, down = feedback.filter(rating="UP").count(), feedback.filter(rating="DOWN").count()
    sessions = ChatSession.objects.filter(created_at__gte=start)
    tickets = SupportTicket.objects.filter(created_at__gte=start)
    attempts_n, answered_n = attempts.count(), answered.count()
    mean_score = attempts.aggregate(v=Avg("score"))["v"]

    kpis = {
        "conversations": sessions.count(),
        "conversations_today": ChatSession.objects.filter(created_at__gte=today).count(),
        "questions": questions.count(),
        "questions_today": ChatMessage.objects.filter(created_at__gte=today, sender=USER).count(),
        "answer_attempts": attempts_n, "answered": answered_n, "unanswered": unanswered.count(),
        "resolution_rate": _rate(answered_n, attempts_n),
        "helpful_rate": _rate(up, up + down), "thumbs_up": up, "thumbs_down": down,
        "escalation_offers": support_turns.filter(escalation_offered=True).count(),
        "escalation_rate": _rate(support_turns.filter(escalation_offered=True).count(), support_turns.count()),
        "avg_support_score": round(mean_score, 3) if mean_score is not None else None,
        "avg_response_seconds": _response_seconds(answers),
        "active_users": questions.filter(session__user__isnull=False).values("session__user").distinct().count(),
        "active_guests": questions.exclude(session__guest_id="").values("session__guest_id").distinct().count(),
        "tickets_created": tickets.count(),
        "open_tickets": SupportTicket.objects.filter(status__in=OPEN_TICKET).count(),
        "open_gaps": KnowledgeGap.objects.filter(
            status__in=[KnowledgeGap.GapStatus.NEW, KnowledgeGap.GapStatus.UNDER_REVIEW]).count(),
        "provider_failures": AIProviderLog.objects.filter(created_at__gte=start, ok=False).count(),
    }
    hourly = [0] * 24
    for row in questions.annotate(h=ExtractHour("created_at")).values("h").annotate(n=Count("id")):
        hourly[row["h"]] = row["n"]
    return {
        "period": {"days": days, "start": start.date().isoformat()},
        "kpis": kpis,
        "series": {"conversations": _daily(sessions, "created_at", start, days),
                   "questions": _daily(questions, "created_at", start, days), "hourly_questions": hourly},
        "breakdowns": {
            "categories": [{"label": r["category"] or "Uncategorised", "count": r["n"]} for r in
                           sessions.values("category").annotate(n=Count("id")).order_by("-n")[:10]],
            "languages": [{"label": r["language"] or "unknown", "count": r["n"]} for r in
                          questions.values("language").annotate(n=Count("id")).order_by("-n")],
            "ai_vs_staff": {"answered_by_ai": answered_n, "handed_to_staff": tickets.count(),
                            "unanswered": kpis["unanswered"]},
            "feedback_reasons": [{"label": r["reason"], "count": r["n"]} for r in
                                 feedback.filter(rating="DOWN").values("reason").annotate(n=Count("id")).order_by("-n")],
        },
        "definitions": DEFINITIONS,
    }


@cached("questions")
def questions(days=30):
    start = period_start(days)
    topics = (ChatMessage.objects.filter(created_at__gte=start, sender=ASSISTANT, superseded=False, grounded=True)
              .exclude(topic="").values("topic").annotate(n=Count("id")).order_by("-n")[:10])
    open_gaps = KnowledgeGap.objects.filter(status__in=["NEW", "UNDER_REVIEW"], last_asked__gte=start)
    return {
        "most_asked_answered": [{"topic": t["topic"], "count": t["n"]} for t in topics],
        "top_gaps": [{"question": g.question, "count": g.occurrences, "category": g.category_hint,
                      "status": g.status, "language": g.language} for g in open_gaps.order_by("-occurrences")[:10]],
    }


@cached("chats")
def chats(days=30):
    """Recent conversation activity without any message text or identity."""
    now = timezone.now()
    last_answer = ChatMessage.objects.filter(session=OuterRef("pk"), sender=ASSISTANT, superseded=False).order_by("-id")
    recent = (ChatSession.objects.filter(last_message_at__isnull=False).order_by("-last_message_at")
              .annotate(last_band=Subquery(last_answer.values("band")[:1]), n=Count("messages"))[:20])
    return {
        "active_last_15_minutes": ChatSession.objects.filter(last_message_at__gte=now - timedelta(minutes=15)).count(),
        "recent": [{"category": s.category or "Uncategorised", "language": s.language, "messages": s.n,
                    "last_band": s.last_band or "", "signed_in": s.user_id is not None,
                    "last_activity": s.last_message_at.isoformat()} for s in recent],
    }


@cached("ai")
def ai_performance(days=30):
    start = period_start(days)
    base = overview(days)["kpis"]
    logs = AIProviderLog.objects.filter(created_at__gte=start)
    providers = []
    for row in logs.values("provider").annotate(calls=Count("id"), ok=Count("id", filter=Q(ok=True)),
                                                 latency=Avg("latency_ms"), prompt=Sum("prompt_tokens"),
                                                 completion=Sum("completion_tokens")).order_by("provider"):
        providers.append({"provider": row["provider"], "calls": row["calls"], "failures": row["calls"] - row["ok"],
                          "failure_rate": _rate(row["calls"] - row["ok"], row["calls"]),
                          "avg_latency_ms": round(row["latency"]) if row["latency"] is not None else None,
                          "prompt_tokens": row["prompt"] or 0, "completion_tokens": row["completion"] or 0})
    answers = ChatMessage.objects.filter(created_at__gte=start, sender=ASSISTANT, superseded=False)
    return {
        "resolution_rate": base["resolution_rate"], "helpful_rate": base["helpful_rate"],
        "unanswered_rate": _rate(base["unanswered"], base["answer_attempts"]),
        "escalation_rate": base["escalation_rate"], "negative_feedback": base["thumbs_down"],
        "avg_response_seconds": base["avg_response_seconds"], "avg_support_score": base["avg_support_score"],
        "source_mix": [{"provider": r["provider"] or "none", "count": r["n"]} for r in
                       answers.filter(grounded=True).values("provider").annotate(n=Count("id")).order_by("-n")],
        "degraded_answers": answers.filter(meta__has_key="degraded").count(),
        "grounding_replacements": answers.filter(meta__has_key="grounding_failed").count(),
        "providers": providers,
    }


@cached("knowledge")
def knowledge_health(days=30):
    soon = timezone.localdate() + timedelta(days=30)
    status_counts = {s: 0 for s in Status.values}
    for model in (FAQ, KnowledgeArticle):
        for row in model.objects.values("status").annotate(n=Count("id")):
            status_counts[row["status"]] += row["n"]
    due = sum(m.objects.filter(status__in=["PUBLISHED", "VERIFIED"], review_date__lte=soon).count() for m in (FAQ, KnowledgeArticle))
    open_gaps = KnowledgeGap.objects.filter(status__in=["NEW", "UNDER_REVIEW"])
    worst = open_gaps.exclude(category_hint="").values("category_hint").annotate(total=Sum("occurrences")).order_by("-total").first()
    missing = open_gaps.order_by("-occurrences").first()
    return {
        "by_status": status_counts,
        "public_now": FAQ.objects.public().count() + KnowledgeArticle.objects.public().count(),
        "due_for_review_30_days": due,
        "gaps": {"new": open_gaps.filter(status="NEW").count(), "under_review": open_gaps.filter(status="UNDER_REVIEW").count()},
        "most_problematic_area": worst["category_hint"] if worst else None,
        "most_requested_missing": missing.question if missing else None,
    }


@cached("tickets")
def ticket_summary(days=30):
    now = timezone.now()
    open_qs = SupportTicket.objects.filter(status__in=OPEN_TICKET)
    ages = [(now - t).total_seconds() / 3600 for t in open_qs.values_list("created_at", flat=True)]
    return {
        "by_status": {r["status"]: r["n"] for r in SupportTicket.objects.values("status").annotate(n=Count("id"))},
        "open": len(ages), "open_unassigned": open_qs.filter(assigned_to__isnull=True).count(),
        "open_urgent": open_qs.filter(priority="URGENT").count(),
        "avg_open_age_hours": round(sum(ages) / len(ages), 1) if ages else None,
        "open_by_department": [{"department": r["department__name"], "count": r["n"]} for r in
                               open_qs.values("department__name").annotate(n=Count("id")).order_by("-n")],
        "created_in_period": SupportTicket.objects.filter(created_at__gte=period_start(days)).count(),
    }

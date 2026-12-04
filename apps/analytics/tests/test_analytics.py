from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.chatbot.models import AIProviderLog
from apps.conversations.models import ChatMessage, ChatSession, Feedback
from apps.knowledge_base.models import KnowledgeGap, Status
from apps.support.models import Department, SupportTicket

pytestmark = pytest.mark.django_db
BASE = "/api/v1/analytics"
ENDPOINTS = ["overview", "questions", "chats", "ai-performance", "knowledge-health", "tickets"]


def session(user=None, guest="", category="", language="en", ago=timedelta(0)):
    s = ChatSession.objects.create(user=user, guest_id=guest or ("" if user else "g-anon"), category=category,
                                   language=language, last_message_at=timezone.now() - ago)
    ChatSession.objects.filter(pk=s.pk).update(created_at=timezone.now() - ago)
    return s


def exchange(s, question="What is the fee?", *, band="high", grounded=True, intent="enquiry", escalation=False,
             topic="Fees", score=0.8, provider="fallback", language="en", gap=timedelta(seconds=2), meta=None,
             superseded=False, at=None):
    at = at or timezone.now()
    q = ChatMessage.objects.create(session=s, sender="USER", content=question, language=language)
    a = ChatMessage.objects.create(session=s, sender="ASSISTANT", content="answer text", language=language, band=band,
                                   grounded=grounded, intent=intent, escalation_offered=escalation, topic=topic,
                                   score=score, provider=provider, meta=meta or {}, superseded=superseded)
    ChatMessage.objects.filter(pk=q.pk).update(created_at=at)
    ChatMessage.objects.filter(pk=a.pk).update(created_at=at + gap)
    return q, a


@pytest.fixture
def seeded(make_user):
    alice = make_user("alice-private")
    s1, s2 = session(alice, category="fees"), session(guest="g1", category="admissions")
    exchange(s1, "SECRET-QUESTION-TEXT", band="high", score=0.9, topic="Fee structure", gap=timedelta(seconds=2))
    exchange(s1, band="medium", score=0.6, topic="Fee structure", gap=timedelta(seconds=4))
    exchange(s2, band="very_low", grounded=False, escalation=True, score=0.1, topic="")
    exchange(s2, "hello", band="", grounded=False, intent="greeting", topic="")
    exchange(s2, "it?", band="", grounded=False, topic="")                       # a clarifying question
    exchange(s2, band="high", superseded=True, topic="Old answer")                # replaced by a regeneration
    return alice


def get(client, name, **params):
    return client.get(f"{BASE}/{name}/", params)


@pytest.fixture
def viewer(api, manager):
    api.force_authenticate(manager)
    return api


def test_an_empty_system_returns_zeros_and_missing_rates_not_errors(viewer):
    data = get(viewer, "overview", days=7).json()["data"]
    assert data["kpis"]["conversations"] == 0 and data["kpis"]["resolution_rate"] is None
    assert data["kpis"]["helpful_rate"] is None and data["kpis"]["avg_response_seconds"] is None
    assert len(data["series"]["conversations"]) == 7 and len(data["series"]["hourly_questions"]) == 24
    for name in ENDPOINTS:
        assert get(viewer, name).status_code == 200


def test_the_headline_numbers_follow_the_stored_data(viewer, seeded):
    k = get(viewer, "overview").json()["data"]["kpis"]
    assert (k["conversations"], k["conversations_today"]) == (2, 2)
    assert k["questions"] == 6                                   # every question typed, including the replaced one
    assert (k["answer_attempts"], k["answered"], k["unanswered"]) == (3, 2, 1)
    assert k["resolution_rate"] == 0.6667
    assert k["escalation_offers"] == 1 and k["escalation_rate"] == 0.25      # 1 offer in 4 answer or hand-over turns
    assert k["avg_support_score"] == 0.533
    assert (k["active_users"], k["active_guests"]) == (1, 1)


def test_response_time_is_the_gap_between_question_and_answer(viewer, seeded):
    kpis = get(viewer, "overview").json()["data"]["kpis"]
    assert 1.5 <= kpis["avg_response_seconds"] <= 2.5            # all seeded answers came 2 to 4 seconds after the question


def test_helpful_rate_and_complaint_reasons(viewer, seeded):
    answers = list(ChatMessage.objects.filter(sender="ASSISTANT"))
    for i, answer in enumerate(answers[:4]):
        Feedback.objects.create(message=answer, guest_id=f"x{i}", rating="UP" if i < 3 else "DOWN",
                                reason="" if i < 3 else "OUTDATED")
    data = get(viewer, "overview").json()["data"]
    assert data["kpis"]["helpful_rate"] == 0.75 and data["kpis"]["thumbs_down"] == 1
    assert data["breakdowns"]["feedback_reasons"] == [{"label": "OUTDATED", "count": 1}]


def test_ai_versus_staff_and_breakdowns(viewer, seeded):
    dept = Department.objects.create(name="Finance", slug="finance")
    SupportTicket.objects.create(number="KU-2026-000001", requester_name="A", requester_email="a@example.com",
                                 subject="s", description="d", department=dept)
    data = get(viewer, "overview").json()["data"]
    assert data["breakdowns"]["ai_vs_staff"] == {"answered_by_ai": 2, "handed_to_staff": 1, "unanswered": 1}
    assert {c["label"]: c["count"] for c in data["breakdowns"]["categories"]} == {"fees": 1, "admissions": 1}
    assert data["breakdowns"]["languages"] == [{"label": "en", "count": 6}]


def test_the_period_limits_what_is_counted_and_series_have_one_point_per_day(viewer, seeded):
    session(ago=timedelta(days=40))
    ChatMessage.objects.filter(pk=ChatMessage.objects.filter(sender="USER").first().pk).update(created_at=timezone.now() - timedelta(days=40))
    week = get(viewer, "overview", days=7).json()["data"]
    assert week["kpis"]["conversations"] == 2 and len(week["series"]["conversations"]) == 7
    assert week["series"]["conversations"][-1]["count"] == 2                 # both sessions started today
    assert sum(p["count"] for p in week["series"]["questions"]) == 5
    cache.clear()
    assert get(viewer, "overview", days=60).json()["data"]["kpis"]["conversations"] == 3


def test_hours_are_counted_in_local_time(viewer, make_user):
    local = timezone.localtime().replace(hour=9, minute=30, second=0, microsecond=0)
    exchange(session(), at=local)
    assert get(viewer, "overview").json()["data"]["series"]["hourly_questions"][9] == 1


def test_no_message_text_or_identity_is_ever_returned(viewer, seeded):
    for name in ENDPOINTS:
        text = get(viewer, name).content.decode()
        assert "SECRET-QUESTION-TEXT" not in text and "alice-private" not in text and "answer text" not in text


def test_only_administrators_and_knowledge_managers_may_look(api, student, staff_user, manager):
    for name in ENDPOINTS:
        assert get(api, name).status_code in (401, 403)
    for denied in (student, staff_user):
        api.force_authenticate(denied)
        assert all(get(api, n).status_code == 403 for n in ENDPOINTS)
    api.force_authenticate(manager)
    assert all(get(api, n).status_code == 200 for n in ENDPOINTS)


@pytest.mark.parametrize("days", ["0", "366", "abc", "-5", "2.5"])
def test_the_period_must_be_a_sensible_whole_number(viewer, days):
    assert get(viewer, "overview", days=days).status_code == 400


def test_most_asked_topics_and_open_gaps(viewer, seeded):
    KnowledgeGap.objects.create(question="Where is the hostel key office?", normalized="where is the hostel key office",
                                occurrences=9, category_hint="accommodation")
    KnowledgeGap.objects.create(question="Closed one", normalized="closed one", occurrences=50, status="RESOLVED")
    data = get(viewer, "questions").json()["data"]
    assert data["most_asked_answered"] == [{"topic": "Fee structure", "count": 2}]
    assert [g["question"] for g in data["top_gaps"]] == ["Where is the hostel key office?"]


def test_recent_conversations_show_activity_without_content(viewer, seeded):
    data = get(viewer, "chats").json()["data"]
    assert data["active_last_15_minutes"] == 2 and len(data["recent"]) == 2
    assert set(data["recent"][0]) == {"category", "language", "messages", "last_band", "signed_in", "last_activity"}


def test_ai_performance_summarises_providers_and_safeguards(viewer, seeded):
    AIProviderLog.objects.create(provider="openai", model="m", ok=True, latency_ms=800, prompt_tokens=100, completion_tokens=20)
    AIProviderLog.objects.create(provider="openai", model="m", ok=True, latency_ms=1000, prompt_tokens=50, completion_tokens=10)
    AIProviderLog.objects.create(provider="openai", model="m", ok=False, error_kind="timeout")
    session_obj = session()
    exchange(session_obj, meta={"degraded": "timeout"})
    exchange(session_obj, meta={"grounding_failed": True})
    data = get(viewer, "ai-performance").json()["data"]
    openai = data["providers"][0]
    assert (openai["calls"], openai["failures"], openai["failure_rate"]) == (3, 1, 0.3333)
    assert (openai["prompt_tokens"], openai["completion_tokens"]) == (150, 30)
    assert openai["avg_latency_ms"] == 600                      # (800 + 1000 + 0) / 3
    assert (data["degraded_answers"], data["grounding_replacements"]) == (1, 1)
    assert data["unanswered_rate"] is not None and data["resolution_rate"] is not None


def test_knowledge_health_counts_every_status_and_names_the_weak_spot(viewer, make_faq, make_article):
    make_faq(Status.PUBLISHED), make_faq(Status.PUBLISHED, review_date=timezone.localdate() + timedelta(days=10))
    make_faq(Status.DRAFT), make_faq(Status.EXPIRED), make_article(Status.PENDING_REVIEW)
    KnowledgeGap.objects.create(question="Hostel fees?", normalized="hostel fees", occurrences=312, category_hint="accommodation")
    KnowledgeGap.objects.create(question="Library hours?", normalized="library hours", occurrences=5, category_hint="library")
    data = get(viewer, "knowledge-health").json()["data"]
    assert data["by_status"]["PUBLISHED"] == 2 and data["by_status"]["DRAFT"] == 1
    assert data["by_status"]["EXPIRED"] == 1 and data["by_status"]["PENDING_REVIEW"] == 1
    assert data["public_now"] == 2 and data["due_for_review_30_days"] == 1
    assert data["gaps"] == {"new": 2, "under_review": 0}
    assert data["most_problematic_area"] == "accommodation" and data["most_requested_missing"] == "Hostel fees?"


def test_ticket_summary(viewer):
    fin, ict = Department.objects.create(name="Finance", slug="finance"), Department.objects.create(name="ICT", slug="ict")
    def ticket(n, dept, status="OPEN", priority="NORMAL"):
        return SupportTicket.objects.create(number=f"KU-2026-00000{n}", requester_name="A", requester_email="a@example.com",
                                            subject="s", description="d", department=dept, status=status, priority=priority)
    ticket(1, fin, priority="URGENT"), ticket(2, fin, "IN_PROGRESS"), ticket(3, ict), ticket(4, ict, "RESOLVED")
    SupportTicket.objects.filter(number="KU-2026-000001").update(created_at=timezone.now() - timedelta(hours=10))
    data = get(viewer, "tickets").json()["data"]
    assert data["open"] == 3 and data["open_unassigned"] == 3 and data["open_urgent"] == 1
    assert data["by_status"] == {"OPEN": 2, "IN_PROGRESS": 1, "RESOLVED": 1}
    assert data["open_by_department"][0] == {"department": "Finance", "count": 2}
    assert 3 <= data["avg_open_age_hours"] <= 4                 # (10 + 0 + 0) / 3


def test_results_are_cached_briefly(viewer, seeded):
    before = get(viewer, "overview").json()["data"]["kpis"]["conversations"]
    session()
    assert get(viewer, "overview").json()["data"]["kpis"]["conversations"] == before
    cache.clear()
    assert get(viewer, "overview").json()["data"]["kpis"]["conversations"] == before + 1


def test_the_overview_uses_a_bounded_number_of_queries(viewer, seeded, django_assert_max_num_queries):
    with django_assert_max_num_queries(40):
        assert get(viewer, "overview").status_code == 200

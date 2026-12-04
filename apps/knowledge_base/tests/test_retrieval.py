from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.knowledge_base.models import FAQ, Category, Status
from apps.knowledge_base.retrieval import search_public

pytestmark = pytest.mark.django_db


@pytest.fixture
def kb(make_faq, make_article):
    return SimpleNamespace(
        pay=make_faq(Status.PUBLISHED, question="How do I pay my tuition fees?",
                     answer="Pay through the bank listed by the finance office.",
                     keywords="payment, school fees"),
        admission=make_faq(Status.PUBLISHED, question="What are the admission requirements?",
                           answer="Ask the admissions office for the list of documents."),
        draft=make_faq(Status.DRAFT, question="Draft tuition secret?", answer="tuition tuition draft"),
        expired=make_faq(Status.EXPIRED, question="Expired tuition answer?", answer="tuition expired"),
        article=make_article(Status.PUBLISHED, title="Accommodation guide",
                             summary="Where students can live.",
                             content="Hostels and private rentals near the campus."),
    )


def test_finds_published_content_and_never_drafts_or_expired(kb):
    hits = search_public("tuition fees")
    assert [h.record for h in hits] == [kb.pay]
    assert hits[0].kind == "faq" and hits[0].strict is True


def test_natural_phrasing_reaches_the_same_answer(kb):
    assert search_public("Where do I pay school fees")[0].record == kb.pay
    assert search_public("I want to pay my fees")[0].record == kb.pay


def test_loose_fallback_is_marked_not_strict(kb):
    hits = search_public("tuition for hostels xylophone")
    assert hits and all(not h.strict for h in hits)
    assert kb.pay in [h.record for h in hits]


def test_nothing_relevant_returns_nothing(kb):
    assert search_public("xylophone zebra") == []


def test_exact_question_match_ranks_first(kb, make_faq):
    exact = make_faq(Status.PUBLISHED, question="Tuition fees", answer="Short.")
    assert search_public("tuition fees")[0].record == exact


def test_articles_are_searched_too(kb):
    hits = search_public("hostels")
    assert hits[0].kind == "article" and hits[0].record == kb.article


def test_language_filter(make_faq):
    sw = make_faq(Status.PUBLISHED, question="Ada ya masomo ni kiasi gani?",
                  answer="Wasiliana na ofisi ya fedha.", language="sw")
    assert [h.record for h in search_public("ada", language="sw")] == [sw]
    assert search_public("ada", language="en") == []


def test_category_filter(kb, make_faq):
    fees = Category.objects.create(name="Fees")
    other = make_faq(Status.PUBLISHED, question="Tuition fees schedule", answer="See finance.", category=fees)
    assert [h.record for h in search_public("tuition fees", category="fees")] == [other]
    assert other not in [h.record for h in search_public("tuition fees", category="admissions")]


def test_limit_is_respected(make_faq):
    for n in range(6):
        make_faq(Status.PUBLISHED, question=f"Library question {n}", answer="The library has rules.")
    assert len(search_public("library", limit=3)) == 3


def test_overdue_and_demo_records_are_not_found(make_faq, settings):
    make_faq(Status.PUBLISHED, question="Overdue hostel info", answer="x",
             review_date=timezone.localdate() - timedelta(days=1))
    make_faq(Status.PUBLISHED, question="Demo hostel info", answer="x", is_demo=True)
    settings.KNOWLEDGE_ALLOW_DEMO = False
    assert search_public("hostel info") == []


@pytest.mark.parametrize("text", ['"unbalanced', "'; DROP TABLE kb_faq; --", "a", "", "   ", "!!!",
                                  "(((", "OR OR AND", "x" * 1000, "\x00null byte"])
def test_hostile_or_degenerate_input_is_safe(kb, text):
    assert isinstance(search_public(text), list)
    assert FAQ.objects.count() >= 4

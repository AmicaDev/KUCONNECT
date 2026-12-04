from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.knowledge_base.models import FAQ, Category, Status
from apps.knowledge_base.text import contains_placeholder, normalize_text

pytestmark = pytest.mark.django_db


def test_database_refuses_published_record_without_review_or_verification_date(category):
    faq = FAQ(question="No dates?", answer="A", category=category, status=Status.PUBLISHED)
    faq.prepare()
    with pytest.raises(IntegrityError), transaction.atomic():
        faq.save()


def test_only_one_active_faq_per_normalised_question_and_language(make_faq):
    make_faq(question="How do I pay?")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_faq(question="how do i PAY")
    make_faq(question="How do I pay?", language="sw")  # other language is allowed


def test_archived_faq_does_not_block_a_new_one(make_faq):
    make_faq(Status.ARCHIVED, question="Where is the library?")
    make_faq(Status.DRAFT, question="Where is the library?")


def test_public_queryset_only_returns_published_verified_current_records(make_faq):
    today = timezone.localdate()
    live = make_faq(Status.PUBLISHED)
    for status in (Status.DRAFT, Status.PENDING_REVIEW, Status.VERIFIED, Status.EXPIRED, Status.ARCHIVED):
        make_faq(status)
    make_faq(Status.PUBLISHED, review_date=today - timedelta(days=1))     # review overdue
    make_faq(Status.PUBLISHED, effective_date=today + timedelta(days=5))  # not yet effective
    current = make_faq(Status.PUBLISHED, effective_date=today - timedelta(days=5))
    assert set(FAQ.objects.public()) == {live, current}


def test_demo_records_are_hidden_unless_explicitly_allowed(make_faq, settings):
    demo = make_faq(Status.PUBLISHED, is_demo=True)
    settings.KNOWLEDGE_ALLOW_DEMO = False
    assert demo not in FAQ.objects.public()
    settings.KNOWLEDGE_ALLOW_DEMO = True
    assert demo in FAQ.objects.public()


def test_normalize_text_ignores_case_punctuation_and_spacing():
    assert normalize_text("  How do I PAY?!  ") == normalize_text("how do i pay")


@pytest.mark.parametrize("text", ["[VERIFIED EMAIL]", "Contact [INSERT VERIFIED INFORMATION] now",
                                  "Opens on [Date]", "Fee: UGX [VERIFIED AMOUNT]"])
def test_unfilled_placeholders_are_detected(text):
    assert contains_placeholder(text)


@pytest.mark.parametrize("text", ["Fees are listed on the Finance page.", "See [the guide](https://example.org)",
                                  "Reference [1] applies.", ""])
def test_normal_text_is_not_flagged(text):
    assert not contains_placeholder(text)


def test_slugs_are_generated_and_unique(make_article):
    first = make_article(title="Admission Guide")
    second = make_article(title="Admission Guide")
    assert (first.slug, second.slug) == ("admission-guide", "admission-guide-2")
    assert Category.objects.create(name="Student Affairs").slug == "student-affairs"

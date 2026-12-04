from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import AuditLog
from apps.knowledge_base import services
from apps.knowledge_base.models import FAQ, KnowledgeArticle, KnowledgeVersion, Status

pytestmark = pytest.mark.django_db


def today():
    return timezone.localdate()


def reviewed(faq, manager, days=90):
    faq = services.transition(faq, "submit", manager)
    return services.transition(faq, "verify", manager, review_date=today() + timedelta(days=days))


def test_full_workflow_makes_a_record_public_and_audits_every_step(make_faq, manager):
    faq = make_faq()
    faq = reviewed(faq, manager)
    assert faq.status == Status.VERIFIED and faq.verified_by == manager and faq.verified_date == today()
    assert faq not in FAQ.objects.public()
    faq = services.transition(faq, "publish", manager)
    assert faq.status == Status.PUBLISHED and faq.published_at is not None
    assert faq in FAQ.objects.public()
    assert AuditLog.objects.filter(action="knowledge.status_changed", object_id=str(faq.pk)).count() == 3


def test_unpublish_and_archive_remove_content_from_public(make_faq, manager):
    faq = make_faq(Status.PUBLISHED)
    faq = services.transition(faq, "unpublish", manager)
    assert faq.status == Status.VERIFIED and faq not in FAQ.objects.public()
    faq = services.transition(faq, "archive", manager)
    assert faq.status == Status.ARCHIVED


def test_non_managers_cannot_change_anything(make_faq, student, staff_user):
    faq = make_faq()
    for actor in (student, staff_user):
        with pytest.raises(PermissionDenied):
            services.transition(faq, "submit", actor)
        with pytest.raises(PermissionDenied):
            services.save_record(faq, actor)
        with pytest.raises(PermissionDenied):
            services.delete_record(faq, actor)


@pytest.mark.parametrize("start,action", [
    (Status.DRAFT, "publish"), (Status.DRAFT, "verify"), (Status.PENDING_REVIEW, "publish"),
    (Status.PUBLISHED, "verify"), (Status.ARCHIVED, "submit"), (Status.VERIFIED, "submit"),
])
def test_invalid_transitions_are_rejected(make_faq, manager, start, action):
    with pytest.raises(ValidationError):
        services.transition(make_faq(start), action, manager)


def test_unknown_action_is_rejected(make_faq, manager):
    with pytest.raises(ValidationError):
        services.transition(make_faq(), "explode", manager)


def test_publishing_requires_a_future_review_date(make_faq, manager):
    faq = make_faq(Status.VERIFIED, review_date=None)
    with pytest.raises(ValidationError) as caught:
        services.transition(faq, "publish", manager)
    assert "review_date" in caught.value.detail
    faq.refresh_from_db()
    past = today() - timedelta(days=1)
    with pytest.raises(ValidationError):
        services.transition(faq, "publish", manager, review_date=past)


def test_placeholder_text_blocks_verification_and_publication(make_faq, manager):
    faq = make_faq(Status.PENDING_REVIEW, answer="Email us at [VERIFIED EMAIL].")
    with pytest.raises(ValidationError):
        services.transition(faq, "verify", manager)
    published_ready = make_faq(Status.VERIFIED, answer="Call [VERIFIED PHONE].")
    with pytest.raises(ValidationError):
        services.transition(published_ready, "publish", manager)


def test_reject_needs_a_reason_and_returns_to_draft(make_faq, manager):
    faq = make_faq(Status.PENDING_REVIEW)
    with pytest.raises(ValidationError):
        services.transition(faq, "reject", manager)
    faq = services.transition(faq, "reject", manager, reason="Fee figure is missing a source.")
    assert faq.status == Status.DRAFT
    assert AuditLog.objects.filter(action="knowledge.status_changed", reason__contains="missing a source").exists()


def test_save_record_creates_a_draft_and_ignores_client_supplied_workflow_fields(category, manager):
    faq = FAQ(question="Can I apply online?", answer="Yes, see the admissions page.", category=category,
              status=Status.PUBLISHED, is_demo=True, version=7, verified_date=today())
    services.save_record(faq, manager)
    faq.refresh_from_db()
    assert (faq.status, faq.version, faq.is_demo, faq.verified_date) == (Status.DRAFT, 1, False, None)
    assert faq.created_by == manager
    assert KnowledgeVersion.objects.filter(object_id=faq.pk, version=1).count() == 1
    assert AuditLog.objects.filter(action="knowledge.created", object_id=str(faq.pk)).exists()


@pytest.mark.parametrize("live", [Status.VERIFIED, Status.PUBLISHED, Status.EXPIRED])
def test_editing_live_content_sends_it_back_to_review(make_faq, manager, live):
    faq = make_faq(live)
    faq.answer = "A different answer."
    services.save_record(faq, manager)
    faq.refresh_from_db()
    assert faq.status == Status.PENDING_REVIEW and faq.version == 2
    assert faq.verified_date is None and faq.verified_by is None and faq.published_at is None
    assert faq not in FAQ.objects.public()
    assert KnowledgeVersion.objects.get(object_id=faq.pk, version=2).snapshot["answer"] == "A different answer."


def test_changing_the_category_counts_as_a_content_change(make_faq, manager):
    from apps.knowledge_base.models import Category

    faq = make_faq(Status.PUBLISHED)
    faq.category = Category.objects.create(name="Fees")
    services.save_record(faq, manager)
    faq.refresh_from_db()
    assert faq.status == Status.PENDING_REVIEW


def test_metadata_only_edits_keep_a_published_record_live(make_faq, manager):
    faq = make_faq(Status.PUBLISHED)
    faq.keywords = "payment, fees"
    faq.priority = 5
    services.save_record(faq, manager)
    faq.refresh_from_db()
    assert faq.status == Status.PUBLISHED and faq.version == 1 and faq in FAQ.objects.public()


def test_tampering_with_protected_fields_on_update_is_undone(make_faq, manager):
    faq = make_faq(Status.PUBLISHED)
    faq.status, faq.verified_date, faq.version, faq.is_demo = Status.ARCHIVED, None, 99, True
    services.save_record(faq, manager)
    faq.refresh_from_db()
    assert (faq.status, faq.version, faq.is_demo) == (Status.PUBLISHED, 1, False)
    assert faq.verified_date == today()


def test_duplicate_question_is_rejected(make_faq, manager, category):
    make_faq(question="Where do I pay?")
    with pytest.raises(ValidationError) as caught:
        services.save_record(FAQ(question="where do i pay", answer="x", category=category), manager)
    assert "question" in caught.value.detail


def test_restoring_an_archived_faq_cannot_create_a_duplicate(make_faq, manager):
    archived = make_faq(Status.ARCHIVED, question="Opening hours?")
    make_faq(Status.DRAFT, question="Opening hours?")
    with pytest.raises(ValidationError):
        services.transition(archived, "restore", manager)


def test_only_draft_or_archived_records_can_be_deleted(make_faq, manager):
    with pytest.raises(ValidationError):
        services.delete_record(make_faq(Status.PUBLISHED), manager)
    draft = make_faq()
    draft.answer = "Changed text"
    services.save_record(draft, manager)  # content change writes a version row
    pk = draft.pk
    assert KnowledgeVersion.objects.filter(object_id=pk).exists()
    services.delete_record(draft, manager)
    assert not FAQ.objects.filter(pk=pk).exists()
    assert not KnowledgeVersion.objects.filter(object_id=pk).exists()
    assert AuditLog.objects.filter(action="knowledge.deleted").exists()


def test_overdue_records_expire_and_current_ones_do_not(make_faq):
    overdue = make_faq(Status.PUBLISHED, review_date=today() - timedelta(days=1))
    overdue_verified = make_faq(Status.VERIFIED, review_date=today() - timedelta(days=3))
    current = make_faq(Status.PUBLISHED)
    assert services.expire_overdue() == 2
    for record in (overdue, overdue_verified, current):
        record.refresh_from_db()
    assert overdue.status == overdue_verified.status == Status.EXPIRED
    assert overdue.published_at is None and current.status == Status.PUBLISHED
    assert AuditLog.objects.filter(action="knowledge.status_changed", actor__isnull=True,
                                   reason="Review date passed").count() == 2
    assert services.expire_overdue() == 0


def test_expired_content_can_be_reopened_and_republished(make_faq, manager):
    faq = make_faq(Status.EXPIRED)
    faq = services.transition(faq, "reopen", manager)
    assert faq.status == Status.PENDING_REVIEW and faq.verified_date is None
    faq = services.transition(faq, "verify", manager, review_date=today() + timedelta(days=60))
    faq = services.transition(faq, "publish", manager)
    assert faq in FAQ.objects.public()


def test_articles_follow_the_same_workflow(make_article, manager):
    article = make_article()
    article = services.transition(article, "submit", manager)
    article = services.transition(article, "verify", manager, review_date=today() + timedelta(days=30))
    article = services.transition(article, "publish", manager)
    assert article in KnowledgeArticle.objects.public()
    article.content = "Rewritten content."
    services.save_record(article, manager)
    assert article not in KnowledgeArticle.objects.public()


# ------------------------------------------------------------------ two-person verification


@pytest.fixture
def second_manager(make_user):
    return make_user("kbadmin2", role="KNOWLEDGE_ADMIN")


def new_draft(category, manager, **extra):
    values = dict(question="Where can I find the fee structure?", answer="On the Finance page.", category=category)
    values.update(extra)
    return services.save_record(FAQ(**values), manager)


def test_the_editor_cannot_verify_their_own_wording(category, manager, second_manager):
    faq = services.transition(new_draft(category, manager), "submit", manager)
    with pytest.raises(ValidationError) as caught:
        services.transition(faq, "verify", manager, review_date=today() + timedelta(days=60))
    assert "different knowledge manager" in str(caught.value.detail)
    faq = services.transition(faq, "verify", second_manager, review_date=today() + timedelta(days=60))
    assert faq.verified_by == second_manager and faq.content_edited_by == manager


def test_a_later_editor_takes_over_the_restriction(category, manager, second_manager):
    faq = new_draft(category, manager)
    faq.answer = "Reworded by the second manager."
    services.save_record(faq, second_manager)
    faq = services.transition(faq, "submit", second_manager)
    with pytest.raises(ValidationError):
        services.transition(faq, "verify", second_manager, review_date=today() + timedelta(days=60))
    assert services.transition(faq, "verify", manager, review_date=today() + timedelta(days=60)).status == Status.VERIFIED


def test_metadata_edits_do_not_change_who_edited_the_wording(category, manager, second_manager):
    faq = new_draft(category, manager)
    faq.keywords = "fees, structure"
    services.save_record(faq, second_manager)
    faq.refresh_from_db()
    assert faq.content_edited_by == manager


def test_the_two_person_rule_can_be_switched_off(category, manager, settings):
    settings.KNOWLEDGE_REQUIRE_SEPARATE_VERIFIER = False
    faq = services.transition(new_draft(category, manager), "submit", manager)
    assert services.transition(faq, "verify", manager, review_date=today() + timedelta(days=60)).status == Status.VERIFIED

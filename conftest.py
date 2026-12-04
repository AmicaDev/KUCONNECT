import itertools
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

PASSWORD = "a-Strong-pass-123"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def make_user(db):
    from apps.accounts.models import User

    def _make(username="amina", email=None, password=PASSWORD, role="STUDENT", verified=True, **extra):
        user = User.objects.create_user(
            username=username, email=email or f"{username}@example.com",
            password=password, role=role, **extra,
        )
        user.email_verified = verified
        user.save(update_fields=["email_verified"])
        return user

    return _make


# ------------------------------------------------------------------ knowledge fixtures shared by several apps


def _status_defaults(status, manager):
    from apps.knowledge_base.models import Status

    today = timezone.localdate()
    data = {}
    if status in (Status.VERIFIED, Status.PUBLISHED, Status.EXPIRED):
        data.update(verified_by=manager, verified_date=today, review_date=today + timedelta(days=90))
    if status == Status.PUBLISHED:
        data["published_at"] = timezone.now()
    if status == Status.EXPIRED:
        data["review_date"] = today - timedelta(days=1)
    return data


@pytest.fixture
def category(db):
    from apps.knowledge_base.models import Category

    return Category.objects.create(name="Admissions")


@pytest.fixture
def manager(make_user):
    return make_user("kbadmin", role="KNOWLEDGE_ADMIN")


@pytest.fixture
def staff_user(make_user):
    return make_user("clerk", role="STAFF")


@pytest.fixture
def student(make_user):
    return make_user("stu", role="STUDENT")


@pytest.fixture
def make_faq(db, category, manager):
    """Create a FAQ directly in the database in any status (bypasses the workflow service)."""
    from apps.knowledge_base.models import FAQ, Status

    counter = itertools.count(1)

    def _make(status=Status.DRAFT, **extra):
        values = dict(question=f"Sample question number {next(counter)}?", answer="A complete sample answer.",
                      category=category, language="en")
        values.update(_status_defaults(status, manager))
        values.update(extra)
        faq = FAQ(status=status, **values)
        faq.prepare()
        faq.save()
        return faq

    return _make


@pytest.fixture
def make_article(db, category, manager):
    from apps.knowledge_base.models import KnowledgeArticle, Status

    counter = itertools.count(1)

    def _make(status=Status.DRAFT, **extra):
        values = dict(title=f"Sample article {next(counter)}", summary="Short summary.",
                      content="Full sample article text.", category=category, language="en")
        values.update(_status_defaults(status, manager))
        values.update(extra)
        article = KnowledgeArticle(status=status, **values)
        article.prepare()
        article.save()
        return article

    return _make

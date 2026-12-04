from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.knowledge_base.models import Category, Status

pytestmark = pytest.mark.django_db


def test_seed_categories_is_idempotent_and_has_no_facts():
    call_command("seed_categories", stdout=StringIO())
    first = Category.objects.count()
    call_command("seed_categories", stdout=StringIO())
    assert Category.objects.count() == first >= 10
    assert Category.objects.filter(name="Admissions", slug="admissions").exists()


def test_expire_command_reports_what_it_did(make_faq):
    make_faq(Status.PUBLISHED, review_date=timezone.localdate() - timedelta(days=2))
    out = StringIO()
    call_command("expire_knowledge", stdout=out)
    assert "Expired 1 record(s)" in out.getvalue()

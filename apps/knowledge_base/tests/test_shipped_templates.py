import io
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.knowledge_base import markdown_import, services
from apps.knowledge_base.models import FAQ, KnowledgeArticle, Status
from apps.knowledge_base.text import contains_placeholder

pytestmark = pytest.mark.django_db
KNOWLEDGE = Path(settings.BASE_DIR) / "knowledge"
EXPECTED = {"AI_RULES", "UNIVERSITY_PROFILE", "ADMISSIONS", "FACULTIES", "PROGRAMMES", "TUITION_FEES",
            "PAYMENT_METHODS", "CAMPUSES", "CONTACTS", "ACADEMIC_CALENDAR", "ACCOMMODATION", "SCHOLARSHIPS",
            "ICT_SERVICES", "LIBRARY", "STUDENT_AFFAIRS", "FAQ"}


def test_all_sixteen_template_files_exist():
    assert {p.stem for p in KNOWLEDGE.glob("*.md")} - {"README"} == EXPECTED


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_each_template_parses_without_errors(name):
    parsed = markdown_import.parse_markdown((KNOWLEDGE / f"{name}.md").read_text(), f"{name}.md")
    assert parsed.errors == [] and parsed.warnings == []
    assert (parsed.kind == "rules") == (name == "AI_RULES")


@pytest.fixture
def imported(manager):
    call_command("seed_categories", stdout=io.StringIO())
    return markdown_import.import_directory(KNOWLEDGE, manager)


def test_templates_import_only_as_drafts_and_nothing_becomes_public(imported):
    assert imported.errors == []
    assert FAQ.objects.count() == 15 and KnowledgeArticle.objects.count() > 40
    for model in (FAQ, KnowledgeArticle):
        assert set(model.objects.values_list("status", flat=True)) == {Status.DRAFT}
        assert not model.objects.public().exists()
    rules = next(f for f in imported.files if f.name == "AI_RULES.md")
    assert "not imported" in rules.note


def test_importing_the_templates_twice_is_harmless(imported, manager):
    first = imported.total("created")
    again = markdown_import.import_directory(KNOWLEDGE, manager)
    assert again.total("created") == 0 and again.total("unchanged") == first


def test_template_records_with_placeholders_cannot_be_verified(imported, make_user):
    reviewer = make_user("kbadmin2", role="KNOWLEDGE_ADMIN")
    review_date = timezone.localdate() + timedelta(days=30)
    blocked = 0
    for record in [*FAQ.objects.all(), *KnowledgeArticle.objects.all()]:
        if not contains_placeholder(*record.text_values()):
            continue
        record = services.transition(record, "submit", reviewer)
        with pytest.raises(ValidationError):
            services.transition(record, "verify", reviewer, review_date=review_date)
        blocked += 1
    assert blocked >= 70

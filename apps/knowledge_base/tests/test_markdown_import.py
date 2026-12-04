from datetime import date, timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import AuditLog
from apps.knowledge_base import markdown_import, services
from apps.knowledge_base.models import (
    FAQ,
    Category,
    KnowledgeArticle,
    KnowledgeSource,
    KnowledgeVersion,
    Status,
)

pytestmark = pytest.mark.django_db

ARTICLE = """---
type: article
category: admissions
department: Admissions
source: Admissions guide
reference: Section 2
---
# Admissions

Intro text that is not a record.

## How applications work
@review_date: 2030-01-31
@summary: Short.

Applications open each year. Send the completed form to the office.

## Required documents
Bring your certificates and a passport photo to the office.
"""

FAQ_FILE = """---
type: faq
category: admissions
---
## Q: Can I apply online?
@keywords: online, apply

Yes, through the website.
"""


def write(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")


def run(folder, actor, **kwargs):
    return markdown_import.import_directory(folder, actor, **kwargs)


def live(model, **filters):
    """Publish a record directly in the database, as if it had been through the workflow."""
    model.objects.filter(**filters).update(
        status=Status.PUBLISHED, verified_date=timezone.localdate(), published_at=timezone.now(),
        review_date=timezone.localdate() + timedelta(days=60),
    )


def test_new_records_are_drafts_with_source_dates_and_history(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    report = run(tmp_path, manager)
    assert report.errors == [] and report.files[0].created == 2
    first = KnowledgeArticle.objects.get(title="How applications work")
    assert (first.status, first.version) == (Status.DRAFT, 1)
    assert first.review_date == date(2030, 1, 31) and first.summary == "Short."
    assert first.created_by == manager and first.content_edited_by == manager
    assert (first.source.name, first.source.department, first.source.reference) == ("Admissions guide", "Admissions", "Section 2")
    assert KnowledgeVersion.objects.count() == 2
    assert AuditLog.objects.filter(action="knowledge.created", reason="Markdown import: ADMISSIONS.md").count() == 2
    assert not KnowledgeArticle.objects.public().exists()


def test_faq_files_use_questions_keywords_and_strip_the_q_prefix(tmp_path, category, manager):
    write(tmp_path, "FAQ.md", FAQ_FILE)
    run(tmp_path, manager)
    faq = FAQ.objects.get()
    assert (faq.question, faq.answer, faq.keywords) == ("Can I apply online?", "Yes, through the website.", "online, apply")


def test_dry_run_reports_but_writes_nothing(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    report = run(tmp_path, manager, dry_run=True)
    assert report.files[0].created == 2
    assert KnowledgeArticle.objects.count() == 0 and KnowledgeSource.objects.count() == 0
    assert AuditLog.objects.filter(action="knowledge.created").count() == 0


def test_reimporting_unchanged_files_changes_nothing(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    run(tmp_path, manager)
    again = run(tmp_path, manager)
    assert (again.files[0].created, again.files[0].updated, again.files[0].unchanged) == (0, 0, 2)
    assert KnowledgeVersion.objects.count() == 2


def test_changed_drafts_are_updated_in_place(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    run(tmp_path, manager)
    write(tmp_path, "ADMISSIONS.md", ARTICLE.replace("completed form", "signed form"))
    report = run(tmp_path, manager)
    article = KnowledgeArticle.objects.get(title="How applications work")
    assert report.files[0].updated == 1 and article.version == 2 and article.status == Status.DRAFT
    assert "signed form" in article.content


def test_live_content_is_never_changed_silently(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    run(tmp_path, manager)
    live(KnowledgeArticle, title="How applications work")
    write(tmp_path, "ADMISSIONS.md", ARTICLE.replace("completed form", "signed form"))

    report = run(tmp_path, manager)
    article = KnowledgeArticle.objects.get(title="How applications work")
    assert report.files[0].updated == 0 and len(report.files[0].skipped) == 1
    assert article.status == Status.PUBLISHED and "completed form" in article.content
    assert article in KnowledgeArticle.objects.public()

    report = run(tmp_path, manager, allow_review_changes=True)
    article.refresh_from_db()
    assert report.files[0].updated == 1 and report.files[0].sent_to_review == 1
    assert article.status == Status.PENDING_REVIEW and article.verified_date is None
    assert article not in KnowledgeArticle.objects.public()


def test_unchanged_live_content_stays_live(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    run(tmp_path, manager)
    live(KnowledgeArticle, title="How applications work")
    report = run(tmp_path, manager)
    assert report.files[0].unchanged == 2
    assert KnowledgeArticle.objects.public().count() == 1


def test_facts_omitted_from_the_file_are_left_alone(tmp_path, category, manager, make_faq):
    make_faq(question="Can I apply online?", answer="Yes, through the website.", keywords="kept")
    write(tmp_path, "FAQ.md", FAQ_FILE.replace("@keywords: online, apply\n", ""))
    report = run(tmp_path, manager)
    assert report.files[0].unchanged == 1 and FAQ.objects.get().keywords == "kept"


def test_a_question_with_the_q_prefix_matches_the_existing_record(tmp_path, category, manager, make_faq):
    make_faq(question="Can I apply online?", answer="Old answer.")
    write(tmp_path, "FAQ.md", FAQ_FILE)
    report = run(tmp_path, manager)
    assert (report.files[0].created, report.files[0].updated) == (0, 1)
    assert FAQ.objects.count() == 1 and FAQ.objects.get().answer == "Yes, through the website."


def test_archived_records_do_not_block_new_ones(tmp_path, category, manager, make_faq):
    make_faq(Status.ARCHIVED, question="Can I apply online?")
    write(tmp_path, "FAQ.md", FAQ_FILE)
    assert run(tmp_path, manager).files[0].created == 1


def test_duplicate_headings_in_one_file_reject_the_whole_file(tmp_path, category, manager):
    write(tmp_path, "A.md", ARTICLE + "\n## required documents!\nSomething else entirely here.\n")
    report = run(tmp_path, manager)
    assert any("duplicate" in e for e in report.files[0].errors)
    assert KnowledgeArticle.objects.count() == 0


def test_duplicates_across_files_are_skipped_with_a_warning(tmp_path, category, manager):
    write(tmp_path, "A.md", ARTICLE)
    write(tmp_path, "B.md", ARTICLE)
    report = run(tmp_path, manager)
    assert report.files[0].created == 2 and report.files[1].created == 0
    assert len(report.files[1].skipped) == 2 and report.files[1].warnings
    assert KnowledgeArticle.objects.count() == 2


def test_identical_text_under_different_titles_is_flagged(tmp_path, category, manager):
    same = "This paragraph is long enough to be compared against other records."
    write(tmp_path, "A.md", f"---\ntype: article\ncategory: admissions\n---\n## First\n{same}\n## Second\n{same}\n")
    report = run(tmp_path, manager)
    assert any("same text" in w for w in report.files[0].warnings) and report.files[0].created == 2


@pytest.mark.parametrize("front,expect", [
    ("category: nowhere", "category"),
    ("category: admissions\nlanguage: fr", "language"),
    ("category: admissions\nreview_date: 31/12/2030", "review_date"),
    ("category: admissions\npriority: 500", "priority"),
])
def test_invalid_front_matter_values_are_reported(tmp_path, category, manager, front, expect):
    write(tmp_path, "BAD.md", f"---\ntype: faq\n{front}\n---\n## A question?\nAn answer.\n")
    report = run(tmp_path, manager)
    assert any(expect in e for e in report.files[0].errors) and FAQ.objects.count() == 0


def test_per_record_category_overrides_the_file_default(tmp_path, category, manager):
    Category.objects.create(name="Fees")
    write(tmp_path, "FAQ.md", "---\ntype: faq\ncategory: admissions\n---\n## What is the fee?\n@category: fees\nSee Finance.\n")
    run(tmp_path, manager)
    assert FAQ.objects.get().category.slug == "fees"


def test_placeholders_import_as_drafts_and_can_never_be_published(tmp_path, category, manager, make_user):
    write(tmp_path, "FAQ.md", "---\ntype: faq\ncategory: admissions\n---\n## Who do I contact?\nEmail [VERIFIED EMAIL].\n")
    report = run(tmp_path, manager)
    faq = FAQ.objects.get()
    assert report.files[0].placeholder_records == 1 and faq.status == Status.DRAFT
    other = make_user("kbadmin2", role="KNOWLEDGE_ADMIN")
    faq = services.transition(faq, "submit", other)
    with pytest.raises(ValidationError):
        services.transition(faq, "verify", other, review_date=timezone.localdate() + timedelta(days=30))
    assert not FAQ.objects.public().exists()


def test_skip_placeholders_option(tmp_path, category, manager):
    write(tmp_path, "FAQ.md", "---\ntype: faq\ncategory: admissions\n---\n## Needs filling?\n[VERIFIED ANSWER]\n## Is ready?\nYes it is.\n")
    report = run(tmp_path, manager, skip_placeholders=True)
    assert report.files[0].created == 1 and len(report.files[0].skipped) == 1
    assert FAQ.objects.get().question == "Is ready?"


def test_imported_content_must_be_verified_by_someone_else(tmp_path, category, manager, make_user):
    write(tmp_path, "FAQ.md", FAQ_FILE)
    run(tmp_path, manager)
    faq = services.transition(FAQ.objects.get(), "submit", manager)
    with pytest.raises(ValidationError):
        services.transition(faq, "verify", manager, review_date=timezone.localdate() + timedelta(days=30))
    reviewer = make_user("kbadmin2", role="KNOWLEDGE_ADMIN")
    assert services.transition(faq, "verify", reviewer, review_date=timezone.localdate() + timedelta(days=30)).status == Status.VERIFIED


def test_one_bad_file_does_not_block_the_others(tmp_path, category, manager):
    write(tmp_path, "BAD.md", "no front matter here")
    write(tmp_path, "FAQ.md", FAQ_FILE)
    report = run(tmp_path, manager)
    assert report.errors and FAQ.objects.count() == 1


def test_rules_and_readme_files_are_not_imported(tmp_path, category, manager):
    write(tmp_path, "AI_RULES.md", "---\ntype: rules\n---\n## Rule\nBe honest.\n")
    write(tmp_path, "README.md", "# Notes")
    report = run(tmp_path, manager)
    assert [f.name for f in report.files] == ["AI_RULES.md"] and "not imported" in report.files[0].note
    assert FAQ.objects.count() == 0 and KnowledgeArticle.objects.count() == 0


def test_unreadable_files_are_reported(tmp_path, category, manager):
    (tmp_path / "BIG.md").write_text("x" * (markdown_import.MAX_FILE_BYTES + 1))
    (tmp_path / "BINARY.md").write_bytes(b"\xff\xfe\x00\x00bad")
    report = run(tmp_path, manager)
    assert len(report.errors) == 2


def test_file_selection(tmp_path, category, manager):
    write(tmp_path, "ADMISSIONS.md", ARTICLE)
    write(tmp_path, "FAQ.md", FAQ_FILE)
    assert [f.name for f in run(tmp_path, manager, files=["faq.md"]).files] == ["FAQ.md"]
    with pytest.raises(ValidationError):
        run(tmp_path, manager, files=["MISSING.md"])
    with pytest.raises(ValidationError):
        run(tmp_path / "nope", manager)


def test_command_output_and_exit_codes(tmp_path, category, manager, student):
    write(tmp_path, "FAQ.md", FAQ_FILE)
    out = StringIO()
    call_command("import_knowledge", actor="kbadmin", path=str(tmp_path), dry_run=True, stdout=out)
    assert "DRY RUN" in out.getvalue() and "created 1" in out.getvalue() and FAQ.objects.count() == 0
    call_command("import_knowledge", actor="kbadmin", path=str(tmp_path), stdout=StringIO())
    assert FAQ.objects.count() == 1
    write(tmp_path, "BAD.md", "oops")
    with pytest.raises(CommandError):
        call_command("import_knowledge", actor="kbadmin", path=str(tmp_path), stdout=StringIO())
    with pytest.raises(CommandError):
        call_command("import_knowledge", actor="stu", path=str(tmp_path), stdout=StringIO())
    with pytest.raises(CommandError):
        call_command("import_knowledge", actor="nobody", path=str(tmp_path), stdout=StringIO())

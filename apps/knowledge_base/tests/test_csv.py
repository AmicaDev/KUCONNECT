import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError

from apps.knowledge_base import csv_io
from apps.knowledge_base.models import FAQ, Category, KnowledgeVersion, Status

pytestmark = pytest.mark.django_db
HEADER = "question,answer,category,language,keywords,priority,review_date\n"


def run(text, manager, **kwargs):
    return csv_io.import_faqs(io.BytesIO(text.encode()), manager, **kwargs)


def test_valid_rows_become_drafts(category, manager):
    report = run(HEADER + "How do I apply?,Use the form.,admissions,en,apply,5,2030-01-01\n"
                          "Can I defer?,Ask the office.,Admissions,sw,,,\n", manager)
    assert (report.total, report.created, report.errors) == (2, 2, [])
    faqs = FAQ.objects.order_by("question")
    assert {f.status for f in faqs} == {Status.DRAFT}
    assert all(f.created_by == manager for f in faqs)
    assert KnowledgeVersion.objects.count() == 2
    assert FAQ.objects.get(question="Can I defer?").language == "sw"  # category matched by name, any case


def test_dry_run_changes_nothing(category, manager):
    report = run(HEADER + "How do I apply?,Use the form.,admissions,,,,\n", manager, dry_run=True)
    assert report.valid == 1 and report.created == 0 and FAQ.objects.count() == 0


def test_any_error_rejects_the_whole_file_unless_partial(category, manager):
    text = HEADER + "Good one?,Yes.,admissions,,,,\nBad one?,No.,nowhere,,,,\n"
    report = run(text, manager)
    assert report.created == 0 and FAQ.objects.count() == 0
    assert report.errors == [{"row": 3, "field": "category", "detail": "Unknown or inactive category."}]
    report = run(text, manager, partial=True)
    assert report.created == 1 and FAQ.objects.count() == 1


def test_duplicates_are_skipped_never_overwritten(category, manager, make_faq):
    make_faq(question="How do I apply?", answer="Original answer.")
    report = run(HEADER + "how do i apply,New answer.,admissions,,,,\n"
                          "Fresh question?,Fresh.,admissions,,,,\nFresh question!,Dup in file.,admissions,,,,\n", manager)
    assert report.created == 1 and report.skipped_duplicates == 2
    assert FAQ.objects.get(question="How do I apply?").answer == "Original answer."


def test_unfilled_placeholders_are_rejected(category, manager):
    report = run(HEADER + "Where is it?,See [VERIFIED LOCATION].,admissions,,,,\n", manager)
    assert report.created == 0 and report.errors[0]["detail"].startswith("Contains an unfilled")


def test_field_level_errors(category, manager):
    report = run(HEADER + "Q one?,A.,admissions,fr,,,\nQ two?,A.,admissions,,,abc,\n"
                          "Q three?,A.,admissions,,,,31-12-2030\n,A.,admissions,,,,\n", manager)
    fields = {(e["row"], e["field"]) for e in report.errors}
    assert fields == {(2, "language"), (3, "priority"), (4, "review_date"), (5, "question")}


@pytest.mark.parametrize("content,fragment", [
    ("", "empty"),
    ("question,answer\nA,B\n", "Missing required column"),
    (HEADER + "q,a,admissions,,,,\n" * 1001, "More than"),
])
def test_unusable_files_are_rejected(category, manager, content, fragment):
    with pytest.raises(ValidationError) as caught:
        run(content, manager)
    assert fragment in str(caught.value.detail)


def test_non_utf8_and_oversized_files_are_rejected(category, manager):
    with pytest.raises(ValidationError):
        csv_io.import_faqs(io.BytesIO(b"\xff\xfe\x00bad"), manager)
    with pytest.raises(ValidationError):
        csv_io.import_faqs(io.BytesIO(b"a" * (csv_io.MAX_BYTES + 1)), manager)


def test_header_names_are_forgiving(category, manager):
    report = run(" Question , ANSWER ,Category\nHeader test?,Fine.,admissions\n", manager)
    assert report.created == 1


def test_export_neutralises_spreadsheet_formulas(make_faq):
    make_faq(question="=HYPERLINK(\"http://evil.example\")", answer="+1 trick")
    text = csv_io.export_faqs(FAQ.objects.all())
    assert text.splitlines()[0].startswith("question,answer,category")
    assert "'=HYPERLINK" in text and "'+1 trick" in text


def upload(text, name="faqs.csv"):
    return SimpleUploadedFile(name, text.encode(), content_type="text/csv")


def test_import_endpoint(api, manager, staff_user, category):
    url = "/api/v1/knowledge/faqs/import/"
    body = HEADER + "Can I apply online?,Yes.,admissions,,,,\n"
    api.force_authenticate(staff_user)
    assert api.post(url, {"file": upload(body)}, format="multipart").status_code == 403
    api.force_authenticate(manager)
    assert api.post(url, {"file": upload(body, "faqs.txt")}, format="multipart").status_code == 400
    assert api.post(url, {}, format="multipart").status_code == 400
    dry = api.post(url, {"file": upload(body), "dry_run": "true"}, format="multipart").json()["data"]
    assert dry["valid_rows"] == 1 and dry["created"] == 0 and FAQ.objects.count() == 0
    done = api.post(url, {"file": upload(body)}, format="multipart").json()["data"]
    assert done["created"] == 1 and FAQ.objects.get().status == Status.DRAFT


def test_export_endpoint(api, manager, staff_user, make_faq):
    make_faq()
    url = "/api/v1/knowledge/faqs/export/"
    api.force_authenticate(staff_user)
    assert api.get(url).status_code == 403
    api.force_authenticate(manager)
    response = api.get(url)
    assert response.status_code == 200 and response["Content-Type"].startswith("text/csv")
    assert "attachment" in response["Content-Disposition"]
    assert b"Sample question" in response.content

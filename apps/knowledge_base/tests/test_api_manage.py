from datetime import timedelta

import pytest
from django.utils import timezone

from apps.knowledge_base.models import FAQ, Category, KnowledgeSource, Status

pytestmark = pytest.mark.django_db
BASE = "/api/v1/knowledge"


def url(record, suffix=""):
    return f"{BASE}/faqs/{record.public_id}/{suffix}"


def payload(**over):
    data = {"question": "How do I register for courses?", "answer": "Register after paying fees.",
            "category": "admissions", "language": "en"}
    data.update(over)
    return data


def future(days=90):
    return (timezone.localdate() + timedelta(days=days)).isoformat()


def test_access_is_limited_by_role(api, student, staff_user, manager, category):
    assert api.get(f"{BASE}/faqs/").status_code in (401, 403)
    api.force_authenticate(student)
    assert api.get(f"{BASE}/faqs/").status_code == 403
    api.force_authenticate(staff_user)
    assert api.get(f"{BASE}/faqs/").status_code == 200
    assert api.post(f"{BASE}/faqs/", payload(), format="json").status_code == 403
    api.force_authenticate(manager)
    assert api.post(f"{BASE}/faqs/", payload(), format="json").status_code == 201


def test_create_ignores_workflow_fields_and_hides_database_ids(api, manager, category):
    api.force_authenticate(manager)
    response = api.post(f"{BASE}/faqs/", payload(status="PUBLISHED", is_demo=True, version=9), format="json")
    data = response.json()["data"]
    assert response.status_code == 201
    assert (data["status"], data["version"], data["is_demo"]) == ("DRAFT", 1, False)
    assert "public_id" in data and "id" not in data


def test_validation_errors(api, manager, category):
    Category.objects.create(name="Hidden", is_active=False)
    api.force_authenticate(manager)
    assert api.post(f"{BASE}/faqs/", payload(category="missing"), format="json").status_code == 400
    assert api.post(f"{BASE}/faqs/", payload(category="hidden"), format="json").status_code == 400
    assert api.post(f"{BASE}/faqs/", payload(source="not-a-uuid"), format="json").status_code == 400
    assert api.post(f"{BASE}/faqs/", payload(question=""), format="json").status_code == 400
    bad_dates = payload(effective_date="2030-02-01", review_date="2030-01-01")
    assert api.post(f"{BASE}/faqs/", bad_dates, format="json").status_code == 400


def test_source_can_be_attached_by_public_id(api, manager, category):
    source = KnowledgeSource.objects.create(name="Admissions guide", department="Admissions")
    api.force_authenticate(manager)
    response = api.post(f"{BASE}/faqs/", payload(source=str(source.public_id)), format="json")
    assert response.status_code == 201
    assert FAQ.objects.get().source == source


def test_duplicate_question_is_a_field_error(api, manager, make_faq):
    make_faq(question="How do I register for courses?")
    api.force_authenticate(manager)
    response = api.post(f"{BASE}/faqs/", payload(), format="json")
    assert response.status_code == 400
    assert response.json()["errors"][0]["field"] == "question"


def test_patch_cannot_change_status_but_content_edit_unpublishes(api, manager, make_faq):
    faq = make_faq(Status.PUBLISHED)
    api.force_authenticate(manager)
    assert api.patch(url(faq), {"status": "DRAFT", "keywords": "fees"}, format="json").json()["data"]["status"] == "PUBLISHED"
    data = api.patch(url(faq), {"answer": "New wording."}, format="json").json()["data"]
    assert data["status"] == "PENDING_REVIEW" and data["version"] == 2


def test_transition_endpoint_runs_the_workflow(api, manager, staff_user, make_faq):
    faq = make_faq()
    api.force_authenticate(staff_user)
    assert api.post(url(faq, "transition/"), {"action": "submit"}, format="json").status_code == 403
    api.force_authenticate(manager)
    assert api.post(url(faq, "transition/"), {"action": "explode"}, format="json").status_code == 400
    assert api.post(url(faq, "transition/"), {"action": "submit"}, format="json").json()["data"]["status"] == "PENDING_REVIEW"
    assert api.post(url(faq, "transition/"), {"action": "reject"}, format="json").status_code == 400  # needs a reason
    verified = api.post(url(faq, "transition/"), {"action": "verify", "review_date": future()}, format="json")
    assert verified.json()["data"]["verified_by"] == "kbadmin"
    published = api.post(url(faq, "transition/"), {"action": "publish"}, format="json")
    assert published.json()["data"]["status"] == "PUBLISHED"
    assert api.get(f"{BASE}/public/faqs/{faq.public_id}/").status_code == 200
    assert api.post(url(faq, "transition/"), {"action": "publish"}, format="json").status_code == 400


def test_versions_endpoint_lists_history(api, manager, make_faq):
    faq = make_faq()
    api.force_authenticate(manager)
    api.patch(url(faq), {"answer": "Second wording."}, format="json")
    api.patch(url(faq), {"answer": "Third wording."}, format="json")
    versions = api.get(url(faq, "versions/")).json()["data"]
    assert [v["version"] for v in versions] == [3, 2]
    assert versions[0]["snapshot"]["answer"] == "Third wording." and versions[0]["changed_by"] == "kbadmin"


def test_delete_rules(api, manager, make_faq):
    published, draft = make_faq(Status.PUBLISHED), make_faq()
    api.force_authenticate(manager)
    assert api.delete(url(published)).status_code == 400
    assert api.delete(url(draft)).status_code == 204
    assert api.get(url(draft)).status_code == 404


def test_list_filters_search_and_ordering(api, manager, staff_user, make_faq):
    fees = Category.objects.create(name="Fees")
    make_faq(Status.PUBLISHED, question="Tuition schedule?", answer="Pay termly.", category=fees)
    make_faq(Status.DRAFT, question="Hostel rules?", answer="Quiet hours apply.")
    make_faq(Status.PUBLISHED, question="Soon due?", review_date=timezone.localdate() + timedelta(days=5))
    api.force_authenticate(staff_user)

    def count(**params):
        return api.get(f"{BASE}/faqs/", params).json()["data"]["count"]

    assert count() == 3
    assert count(status="DRAFT") == 1
    assert count(category="fees") == 1
    assert count(q="quiet") == 1
    assert count(due_for_review="1") == 1
    assert count(ordering="; DROP TABLE") == 3  # unknown ordering is ignored
    assert api.get(f"{BASE}/faqs/", {"status": "BOGUS"}).status_code == 400


def test_lists_are_paginated(api, staff_user, make_faq):
    for _ in range(3):
        make_faq()
    api.force_authenticate(staff_user)
    data = api.get(f"{BASE}/faqs/", {"page_size": 2}).json()["data"]
    assert data["count"] == 3 and len(data["results"]) == 2 and data["next"]


def test_articles_endpoint_creates_slugged_drafts(api, manager, category):
    api.force_authenticate(manager)
    response = api.post(f"{BASE}/articles/", {"title": "Campus Life Guide", "content": "Text.",
                                              "category": "admissions"}, format="json")
    assert response.status_code == 201
    assert response.json()["data"]["slug"] == "campus-life-guide"


def test_category_management(api, manager, staff_user, make_faq, category):
    api.force_authenticate(staff_user)
    assert api.post(f"{BASE}/categories/", {"name": "Library"}, format="json").status_code == 403
    api.force_authenticate(manager)
    created = api.post(f"{BASE}/categories/", {"name": "Library Services"}, format="json")
    assert created.status_code == 201 and created.json()["data"]["slug"] == "library-services"
    make_faq()
    assert api.delete(f"{BASE}/categories/{category.slug}/").status_code == 400  # in use
    assert api.delete(f"{BASE}/categories/library-services/").status_code == 204


def test_source_management(api, manager):
    api.force_authenticate(manager)
    created = api.post(f"{BASE}/sources/", {"name": "Fee structure 2026", "department": "Finance"}, format="json")
    assert created.status_code == 201 and "public_id" in created.json()["data"]
    assert api.get(f"{BASE}/sources/").json()["data"]["count"] == 1

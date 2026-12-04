import uuid

import pytest

from apps.knowledge_base.models import Category, Status

pytestmark = pytest.mark.django_db
BASE = "/api/v1/knowledge"
INTERNAL_KEYS = {"id", "pk", "verified_by", "created_by", "updated_by", "status", "review_date", "is_demo"}


@pytest.fixture
def published(make_faq, source):
    return make_faq(Status.PUBLISHED, question="How do I pay my tuition fees?",
                    answer="Pay through the bank.", source=source)


@pytest.fixture
def source(db):
    from apps.knowledge_base.models import KnowledgeSource

    return KnowledgeSource.objects.create(name="Payment methods", department="Finance")


def test_search_returns_only_public_content_without_internal_fields(api, published, make_faq):
    make_faq(Status.DRAFT, question="Draft about tuition fees", answer="draft")
    body = api.get(f"{BASE}/search/", {"q": "tuition fees"}).json()
    assert body["success"] is True
    results = body["data"]["results"]
    assert len(results) == 1
    hit = results[0]
    assert hit["title"] == published.question and hit["text"] == "Pay through the bank."
    assert hit["source"] == {"name": "Payment methods", "department": "Finance", "reference": ""}
    assert hit["status_label"] == "Verified" and hit["verified_date"]
    assert not INTERNAL_KEYS & set(hit)
    assert not INTERNAL_KEYS & set(hit["category"])


def test_search_with_no_match_is_an_empty_list_not_an_error(api, published):
    assert api.get(f"{BASE}/search/", {"q": "xylophone"}).json()["data"]["results"] == []


def test_search_validates_parameters(api):
    assert api.get(f"{BASE}/search/", {"q": "x", "language": "fr"}).status_code == 400
    assert api.get(f"{BASE}/search/", {"q": "x", "limit": "many"}).status_code == 400
    assert api.get(f"{BASE}/search/", {"q": "x", "limit": "999"}).status_code == 200


def test_public_lists_exclude_unpublished(api, published, make_faq, make_article):
    for status in (Status.DRAFT, Status.PENDING_REVIEW, Status.VERIFIED, Status.EXPIRED, Status.ARCHIVED):
        make_faq(status)
        make_article(status)
    faqs = api.get(f"{BASE}/public/faqs/").json()["data"]
    assert faqs["count"] == 1 and faqs["results"][0]["public_id"] == str(published.public_id)
    assert api.get(f"{BASE}/public/articles/").json()["data"]["count"] == 0
    assert not INTERNAL_KEYS & set(faqs["results"][0])


def test_public_detail_hides_non_public_records(api, published, make_faq, make_article):
    draft, draft_article = make_faq(Status.DRAFT), make_article(Status.DRAFT)
    assert api.get(f"{BASE}/public/faqs/{published.public_id}/").status_code == 200
    assert api.get(f"{BASE}/public/faqs/{draft.public_id}/").status_code == 404
    assert api.get(f"{BASE}/public/faqs/{uuid.uuid4()}/").status_code == 404
    assert api.get(f"{BASE}/public/articles/{draft_article.slug}/").status_code == 404


def test_public_article_by_slug(api, make_article):
    article = make_article(Status.PUBLISHED, title="Campus guide")
    data = api.get(f"{BASE}/public/articles/{article.slug}/").json()["data"]
    assert data["title"] == "Campus guide" and data["status_label"] == "Verified"


def test_public_filters(api, published, make_faq):
    fees = Category.objects.create(name="Fees")
    make_faq(Status.PUBLISHED, category=fees)
    make_faq(Status.PUBLISHED, language="sw", question="Swali la mfano?")
    assert api.get(f"{BASE}/public/faqs/", {"category": "fees"}).json()["data"]["count"] == 1
    assert api.get(f"{BASE}/public/faqs/", {"language": "sw"}).json()["data"]["count"] == 1


def test_public_categories_list_only_active_ones(api, category):
    Category.objects.create(name="Hidden", is_active=False)
    data = api.get(f"{BASE}/public/categories/").json()["data"]
    assert [c["slug"] for c in data] == ["admissions"]


def test_public_endpoints_need_no_login_but_management_does(api):
    assert api.get(f"{BASE}/public/faqs/").status_code == 200
    assert api.get(f"{BASE}/faqs/").status_code in (401, 403)

import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory

from apps.accounts.models import User
from apps.knowledge_base.admin import FAQAdmin
from apps.knowledge_base.models import FAQ, Status

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_site_user(db):
    return User.objects.create_superuser("root", "root@example.com", "a-Strong-pass-123")


def build_request(user):
    request = RequestFactory().post("/")
    request.user = user
    return request


def test_admin_edits_go_through_the_workflow(make_faq, admin_site_user):
    faq = make_faq(Status.PUBLISHED)
    faq.answer = "Edited in the admin."
    FAQAdmin(FAQ, AdminSite()).save_model(build_request(admin_site_user), faq, None, True)
    faq.refresh_from_db()
    assert faq.status == Status.PENDING_REVIEW and faq.version == 2


def test_workflow_fields_are_read_only_in_admin(admin_site_user):
    readonly = set(FAQAdmin(FAQ, AdminSite()).get_readonly_fields(build_request(admin_site_user)))
    assert {"status", "verified_by", "verified_date", "published_at", "version", "is_demo"} <= readonly


def test_only_draft_or_archived_records_can_be_deleted_in_admin(make_faq, admin_site_user):
    model_admin = FAQAdmin(FAQ, AdminSite())
    request = build_request(admin_site_user)
    assert model_admin.has_delete_permission(request, make_faq(Status.PUBLISHED)) is False
    assert model_admin.has_delete_permission(request, make_faq(Status.DRAFT)) is True
    assert "delete_selected" not in model_admin.get_actions(request)

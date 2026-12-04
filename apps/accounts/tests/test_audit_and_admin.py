import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory

from apps.accounts import audit
from apps.accounts.admin import UserAdmin
from apps.accounts.models import AuditLog, User

pytestmark = pytest.mark.django_db


def test_audit_masks_sensitive_keys(make_user):
    user = make_user("amina")
    entry = audit.record("test.action", actor=user, obj=user,
                         previous={"password": "hunter2", "role": "STUDENT"},
                         new={"api_key": "sk-123", "role": "STAFF"})
    assert entry.previous == {"password": "[REDACTED]", "role": "STUDENT"}
    assert entry.new == {"api_key": "[REDACTED]", "role": "STAFF"}


def test_audit_entries_are_append_only(make_user):
    entry = audit.record("test.action", actor=make_user("amina"))
    entry.reason = "tampered"
    with pytest.raises(ValueError):
        entry.save()
    with pytest.raises(ValueError):
        entry.delete()
    assert AuditLog.objects.count() == 1


def test_anonymous_actor_is_stored_as_null():
    from django.contrib.auth.models import AnonymousUser

    entry = audit.record("test.anonymous", actor=AnonymousUser())
    assert entry.actor is None


def test_admin_role_change_is_audited(make_user):
    superuser = User.objects.create_superuser("root", "root@example.com", "a-Strong-pass-123")
    target = make_user("amina")
    request = RequestFactory().post("/")
    request.user = superuser
    target.role = User.Role.MODERATOR
    UserAdmin(User, AdminSite()).save_model(request, target, form=None, change=True)
    entry = AuditLog.objects.get(action="user.role_changed")
    assert entry.previous == {"role": "STUDENT"} and entry.new == {"role": "MODERATOR"}
    assert entry.actor == superuser


def test_non_superusers_cannot_edit_privileged_fields(make_user):
    staff = make_user("clerk", role="ADMIN", is_staff=True)
    request = RequestFactory().get("/")
    request.user = staff
    readonly = UserAdmin(User, AdminSite()).get_readonly_fields(request)
    assert {"role", "is_superuser", "is_staff", "groups"} <= set(readonly)


def test_superuser_gets_superadmin_role_and_verified_email():
    admin = User.objects.create_superuser("root", "root@example.com", "a-Strong-pass-123")
    assert admin.role == User.Role.SUPERADMIN and admin.email_verified is True

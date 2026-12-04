from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.accounts import permissions as perms
from apps.accounts import roles
from apps.accounts.models import User
from apps.accounts.throttling import RoleAwareUserRateThrottle

pytestmark = pytest.mark.django_db


def req(user, session=None):
    return SimpleNamespace(user=user, session=session or {})


def test_role_constants_match_the_user_model():
    assert roles.ALL_ROLES == {value for value, _ in User.Role.choices}


@pytest.mark.parametrize(
    "role,permission,expected",
    [
        ("STUDENT", perms.IsAdminRole, False),
        ("STUDENT", perms.IsStaffRole, False),
        ("STUDENT", perms.IsStudentRole, True),
        ("STAFF", perms.IsStaffRole, True),
        ("STAFF", perms.IsAdminRole, False),
        ("ADMIN", perms.IsAdminRole, True),
        ("ADMIN", perms.IsSuperAdmin, False),
        ("SUPERADMIN", perms.IsSuperAdmin, True),
        ("KNOWLEDGE_ADMIN", perms.IsKnowledgeManager, True),
        ("LECTURER", perms.IsKnowledgeManager, False),
        ("LECTURER", perms.IsAcademicReviewer, True),
        ("MODERATOR", perms.IsModeratorRole, True),
        ("STAFF", perms.IsModeratorRole, False),
    ],
)
def test_role_permissions(make_user, role, permission, expected):
    user = make_user(f"u_{role.lower()}", role=role)
    assert permission().has_permission(req(user), None) is expected


def test_anonymous_and_inactive_users_have_no_role_access(make_user):
    assert perms.IsStudentRole().has_permission(req(AnonymousUser()), None) is False
    inactive = make_user("gone", is_active=False)
    assert perms.IsStudentRole().has_permission(req(inactive), None) is False


def test_role_required_factory(make_user):
    permission = perms.role_required("STAFF", "LECTURER")
    assert permission().has_permission(req(make_user("l", role="LECTURER")), None)
    assert not permission().has_permission(req(make_user("s", role="STUDENT")), None)


def test_guest_or_authenticated(make_user):
    guest = req(AnonymousUser(), {"guest_id": "abc"})
    assert perms.GuestOrAuthenticated().has_permission(guest, None)
    assert not perms.GuestOrAuthenticated().has_permission(req(AnonymousUser()), None)
    assert perms.GuestOrAuthenticated().has_permission(req(make_user("amina")), None)


def test_admin_roles_get_the_higher_throttle_tier(make_user):
    admin, student = make_user("boss", role="ADMIN"), make_user("amina")
    throttle = RoleAwareUserRateThrottle()
    throttle.allow_request(req(admin), None)
    assert throttle.scope == "admin"
    throttle = RoleAwareUserRateThrottle()
    throttle.allow_request(req(student), None)
    assert throttle.scope == "user"

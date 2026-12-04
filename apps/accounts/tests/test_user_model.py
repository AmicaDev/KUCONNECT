import pytest
from django.db import IntegrityError

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


def test_new_users_default_to_student_role():
    user = User.objects.create_user("amina", "amina@example.com", "a-Strong-pass-123")
    assert user.role == User.Role.STUDENT
    assert user.check_password("a-Strong-pass-123")


def test_email_is_normalised_to_lowercase():
    user = User.objects.create_user("juma", "  Juma@Example.COM ", "a-Strong-pass-123")
    assert user.email == "juma@example.com"


def test_email_must_be_unique():
    User.objects.create_user("one", "same@example.com", "a-Strong-pass-123")
    with pytest.raises(IntegrityError):
        User.objects.create_user("two", "same@example.com", "a-Strong-pass-123")


def test_superuser_gets_superadmin_role():
    admin = User.objects.create_superuser("root", "root@example.com", "a-Strong-pass-123")
    assert admin.role == User.Role.SUPERADMIN
    assert admin.is_staff and admin.is_superuser

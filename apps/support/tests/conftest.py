import io

import pytest
from django.core.management import call_command

from apps.support.models import Department, DepartmentMember


@pytest.fixture
def departments(db):
    call_command("seed_departments", stdout=io.StringIO())
    return {d.slug: d for d in Department.objects.all()}


def _staff(make_user, departments, username, slug, **extra):
    user = make_user(username, role="STAFF", **extra)
    DepartmentMember.objects.create(department=departments[slug], user=user)
    return user


@pytest.fixture
def finance_staff(make_user, departments):
    return _staff(make_user, departments, "fin", "finance")


@pytest.fixture
def ict_staff(make_user, departments):
    return _staff(make_user, departments, "ict", "ict")


@pytest.fixture
def admin_user(make_user):
    return make_user("boss", role="ADMIN")


@pytest.fixture
def alice(make_user):
    return make_user("alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob")

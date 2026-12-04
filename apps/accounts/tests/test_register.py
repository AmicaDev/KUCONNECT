import pytest

from apps.accounts.models import AuditLog, StudentProfile, User

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/register/"


def payload(**over):
    data = {
        "email": "Amina@Example.com", "username": "amina", "first_name": "Amina",
        "last_name": "N", "password": "a-Strong-pass-123", "password_confirm": "a-Strong-pass-123",
    }
    data.update(over)
    return data


def test_register_creates_unverified_student_profile_and_sends_email(api, mailoutbox):
    response = api.post(URL, payload(), format="json")
    body = response.json()
    assert response.status_code == 201
    assert body["success"] is True and body["data"]["verification_required"] is True
    user = User.objects.get(username="amina")
    assert user.email == "amina@example.com"
    assert user.role == User.Role.STUDENT and user.email_verified is False
    assert StudentProfile.objects.filter(user=user).exists()
    assert len(mailoutbox) == 1
    assert "/verify-email?token=" in mailoutbox[0].body
    assert AuditLog.objects.filter(action="user.registered", object_id=str(user.pk)).exists()


def test_register_never_returns_password_or_hash(api):
    text = api.post(URL, payload(), format="json").content.decode()
    assert "a-Strong-pass-123" not in text and "pbkdf2" not in text and "md5" not in text


def test_role_cannot_be_self_assigned(api):
    api.post(URL, payload(role="SUPERADMIN", is_staff=True, is_superuser=True), format="json")
    user = User.objects.get(username="amina")
    assert user.role == User.Role.STUDENT and not user.is_staff and not user.is_superuser


def test_duplicate_email_and_username_are_rejected_case_insensitively(api, make_user):
    make_user("amina", email="amina@example.com")
    response = api.post(URL, payload(email="AMINA@example.com", username="AMINA"), format="json")
    fields = {e["field"] for e in response.json()["errors"]}
    assert response.status_code == 400
    assert {"email", "username"} <= fields


@pytest.mark.parametrize("password", ["short1!", "qwertyuiop", "1234567890123"])
def test_weak_passwords_are_rejected(api, password):
    response = api.post(URL, payload(password=password, password_confirm=password), format="json")
    assert response.status_code == 400
    assert "password" in {e["field"] for e in response.json()["errors"]}


def test_password_mismatch_is_rejected(api):
    response = api.post(URL, payload(password_confirm="different-pass-999"), format="json")
    assert response.status_code == 400
    assert "password_confirm" in {e["field"] for e in response.json()["errors"]}


def test_invalid_username_and_markup_in_names_are_rejected(api):
    response = api.post(URL, payload(username="a b!", first_name="<script>"), format="json")
    fields = {e["field"] for e in response.json()["errors"]}
    assert response.status_code == 400 and {"username", "first_name"} <= fields


def test_no_verification_email_when_not_required(api, settings, mailoutbox):
    settings.EMAIL_VERIFICATION_REQUIRED = False
    response = api.post(URL, payload(), format="json")
    assert response.json()["data"]["verification_required"] is False
    assert mailoutbox == []

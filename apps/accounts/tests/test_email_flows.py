import re
from urllib.parse import unquote

import pytest

from apps.accounts import tokens
from apps.accounts.models import AuditLog, User

pytestmark = pytest.mark.django_db
PASSWORD = "a-Strong-pass-123"
NEW_PASSWORD = "another-Strong-pass-456"


def extract(mail, name):
    return unquote(re.search(rf"{name}=([^\s&]+)", mail.body).group(1))


def test_verify_email_marks_user_verified_and_is_audited(api, make_user, mailoutbox):
    user = make_user("amina", verified=False)
    api.post("/api/v1/auth/resend-verification/", {"email": user.email}, format="json")
    token = extract(mailoutbox[0], "token")
    response = api.post("/api/v1/auth/verify-email/", {"token": token}, format="json")
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.email_verified is True
    assert AuditLog.objects.filter(action="user.email_verified").exists()


def test_invalid_expired_and_stale_tokens_are_rejected(api, make_user, monkeypatch):
    user = make_user("amina", verified=False)
    assert api.post("/api/v1/auth/verify-email/", {"token": "garbage"}, format="json").status_code == 400
    token = tokens.make_verification_token(user)
    monkeypatch.setattr(tokens, "VERIFY_MAX_AGE", -1)
    assert api.post("/api/v1/auth/verify-email/", {"token": token}, format="json").status_code == 400
    monkeypatch.undo()
    user.email = "changed@example.com"
    user.save()
    assert api.post("/api/v1/auth/verify-email/", {"token": token}, format="json").status_code == 400


def test_resend_is_generic_sends_only_when_needed_and_has_cooldown(api, make_user, mailoutbox):
    make_user("amina", verified=False)
    make_user("juma", verified=True)
    messages = set()
    for email in ("ghost@example.com", "juma@example.com", "amina@example.com"):
        response = api.post("/api/v1/auth/resend-verification/", {"email": email}, format="json")
        assert response.status_code == 200
        messages.add(response.json()["message"])
    assert len(messages) == 1  # identical wording whatever the address
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ["amina@example.com"]
    api.post("/api/v1/auth/resend-verification/", {"email": "amina@example.com"}, format="json")
    assert len(mailoutbox) == 1  # cooldown


def test_password_reset_full_flow(api, make_user, mailoutbox):
    user = make_user("amina")
    response = api.post("/api/v1/auth/password-reset/", {"email": user.email}, format="json")
    assert response.status_code == 200 and len(mailoutbox) == 1
    uid, token = extract(mailoutbox[0], "uid"), extract(mailoutbox[0], "token")
    body = {"uid": uid, "token": token, "new_password": NEW_PASSWORD, "new_password_confirm": NEW_PASSWORD}
    assert api.post("/api/v1/auth/password-reset/confirm/", body, format="json").status_code == 200
    user = User.objects.get(pk=user.pk)
    assert user.check_password(NEW_PASSWORD) and not user.check_password(PASSWORD)
    # the link works only once
    assert api.post("/api/v1/auth/password-reset/confirm/", body, format="json").status_code == 400
    assert AuditLog.objects.filter(action="user.password_reset").exists()


def test_password_reset_request_does_not_reveal_unknown_emails(api, make_user, mailoutbox):
    make_user("amina")
    known = api.post("/api/v1/auth/password-reset/", {"email": "amina@example.com"}, format="json")
    unknown = api.post("/api/v1/auth/password-reset/", {"email": "ghost@example.com"}, format="json")
    assert known.json()["message"] == unknown.json()["message"]
    assert len(mailoutbox) == 1


def test_password_reset_rejects_weak_password_and_bad_token(api, make_user, mailoutbox):
    user = make_user("amina")
    api.post("/api/v1/auth/password-reset/", {"email": user.email}, format="json")
    uid, token = extract(mailoutbox[0], "uid"), extract(mailoutbox[0], "token")
    weak = {"uid": uid, "token": token, "new_password": "12345678", "new_password_confirm": "12345678"}
    assert api.post("/api/v1/auth/password-reset/confirm/", weak, format="json").status_code == 400
    bad = {"uid": uid, "token": "bad", "new_password": NEW_PASSWORD, "new_password_confirm": NEW_PASSWORD}
    assert api.post("/api/v1/auth/password-reset/confirm/", bad, format="json").status_code == 400


def test_password_change_requires_current_password_and_keeps_session(api, make_user):
    make_user("amina")
    api.post("/api/v1/auth/login/", {"identifier": "amina", "password": PASSWORD}, format="json")
    wrong = {"current_password": "nope-nope-nope", "new_password": NEW_PASSWORD, "new_password_confirm": NEW_PASSWORD}
    assert api.post("/api/v1/auth/password-change/", wrong, format="json").status_code == 400
    good = {**wrong, "current_password": PASSWORD}
    assert api.post("/api/v1/auth/password-change/", good, format="json").status_code == 200
    assert api.get("/api/v1/auth/session/").json()["data"]["authenticated"] is True
    assert User.objects.get(username="amina").check_password(NEW_PASSWORD)


def test_password_change_requires_login(api):
    body = {"current_password": "x", "new_password": NEW_PASSWORD, "new_password_confirm": NEW_PASSWORD}
    assert api.post("/api/v1/auth/password-change/", body, format="json").status_code in (401, 403)

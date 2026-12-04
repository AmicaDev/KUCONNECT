import pytest

pytestmark = pytest.mark.django_db


def test_guest_session_is_stable_and_has_no_account(api):
    first = api.post("/api/v1/auth/guest/", format="json").json()["data"]
    second = api.post("/api/v1/auth/guest/", format="json").json()["data"]
    assert first["role"] == "GUEST" and first["guest_id"]
    assert first["guest_id"] == second["guest_id"]
    session = api.get("/api/v1/auth/session/").json()["data"]
    assert session == {"authenticated": False, "user": None, "guest": True}


def test_guest_cannot_use_authenticated_endpoints(api):
    api.post("/api/v1/auth/guest/", format="json")
    assert api.get("/api/v1/auth/me/").status_code in (401, 403)


def test_signed_in_user_is_not_turned_into_a_guest(api, make_user):
    make_user("amina")
    api.post("/api/v1/auth/login/", {"identifier": "amina", "password": "a-Strong-pass-123"}, format="json")
    data = api.post("/api/v1/auth/guest/", format="json").json()["data"]
    assert data == {"role": "STUDENT", "guest_id": None}


def test_csrf_endpoint_sets_cookie(api):
    response = api.get("/api/v1/auth/csrf/")
    assert response.status_code == 200 and "csrftoken" in response.cookies


def test_session_endpoint_never_exposes_secrets(api, make_user):
    make_user("amina")
    api.post("/api/v1/auth/login/", {"identifier": "amina", "password": "a-Strong-pass-123"}, format="json")
    text = api.get("/api/v1/auth/session/").content.decode()
    assert "password" not in text and "pbkdf2" not in text and "md5" not in text

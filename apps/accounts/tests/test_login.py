import pytest
from rest_framework.test import APIClient

from apps.accounts.throttling import AuthRateThrottle

pytestmark = pytest.mark.django_db
LOGIN = "/api/v1/auth/login/"
SESSION = "/api/v1/auth/session/"
PASSWORD = "a-Strong-pass-123"


def login(api, identifier="amina", password=PASSWORD):
    return api.post(LOGIN, {"identifier": identifier, "password": password}, format="json")


def test_login_with_username_or_email_case_insensitive(api, make_user):
    make_user("amina", email="amina@example.com")
    assert login(api, "AMINA").status_code == 200
    assert login(APIClient(), "Amina@Example.com").status_code == 200


def test_login_creates_session_and_logout_ends_it(api, make_user):
    make_user("amina")
    assert api.get(SESSION).json()["data"]["authenticated"] is False
    body = login(api).json()
    assert body["success"] and body["data"]["user"]["username"] == "amina"
    assert api.get(SESSION).json()["data"]["authenticated"] is True
    assert api.get("/api/v1/auth/me/").status_code == 200
    assert api.post("/api/v1/auth/logout/").status_code == 200
    assert api.get(SESSION).json()["data"]["authenticated"] is False
    assert api.get("/api/v1/auth/me/").status_code in (401, 403)


def test_wrong_password_and_unknown_user_look_identical(api, make_user):
    make_user("amina")
    wrong = login(api, "amina", "nope-nope-nope")
    unknown = login(APIClient(), "ghost", "nope-nope-nope")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["message"] == unknown.json()["message"]


def test_unverified_user_cannot_sign_in_when_verification_required(api, make_user):
    make_user("amina", verified=False)
    response = login(api)
    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "email_not_verified"


def test_unverified_user_can_sign_in_when_verification_not_required(api, make_user, settings):
    settings.EMAIL_VERIFICATION_REQUIRED = False
    make_user("amina", verified=False)
    assert login(api).status_code == 200


def test_inactive_user_cannot_sign_in(api, make_user):
    make_user("amina", is_active=False)
    assert login(api).status_code == 401


def test_lockout_after_repeated_failures_even_with_correct_password(api, make_user, settings):
    settings.LOGIN_MAX_ATTEMPTS = 3
    make_user("amina")
    for _ in range(3):
        assert login(api, password="wrong-wrong-wrong").status_code == 401
    locked = login(api)  # correct password, still blocked
    assert locked.status_code == 429
    assert locked.json()["errors"][0]["code"] == "account_locked"


def test_lockout_is_per_account(api, make_user, settings):
    settings.LOGIN_MAX_ATTEMPTS = 2
    make_user("amina")
    make_user("juma")
    for _ in range(2):
        login(api, "amina", "wrong-wrong-wrong")
    assert login(api, "amina").status_code == 429
    assert login(APIClient(), "juma").status_code == 200


def test_successful_login_resets_failure_count(api, make_user, settings):
    settings.LOGIN_MAX_ATTEMPTS = 3
    make_user("amina")
    login(api, password="wrong-wrong-wrong")
    login(api, password="wrong-wrong-wrong")
    assert login(api).status_code == 200
    login(api, password="wrong-wrong-wrong")
    login(api, password="wrong-wrong-wrong")
    assert login(api).status_code == 200


def test_csrf_is_enforced_for_anonymous_login(make_user):
    make_user("amina")
    client = APIClient(enforce_csrf_checks=True)
    assert client.post(LOGIN, {"identifier": "amina", "password": PASSWORD}, format="json").status_code == 403
    client.get("/api/v1/auth/csrf/")
    token = client.cookies["csrftoken"].value
    response = client.post(LOGIN, {"identifier": "amina", "password": PASSWORD}, format="json",
                           HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 200


def test_auth_endpoints_are_rate_limited_per_ip(api, make_user, monkeypatch):
    monkeypatch.setitem(AuthRateThrottle.THROTTLE_RATES, "auth", "2/min")
    make_user("amina")
    codes = [login(api, "amina", "wrong-wrong-wrong").status_code for _ in range(4)]
    assert codes[:2] == [401, 401]
    assert codes[2] == 429
    assert api.post(LOGIN, {"identifier": "x", "password": "y"}, format="json").json()["success"] is False

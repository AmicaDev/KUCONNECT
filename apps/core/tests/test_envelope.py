import pytest
from rest_framework.test import APIClient

pytestmark = [pytest.mark.django_db, pytest.mark.urls("apps.core.tests.urls_for_tests")]


def test_unauthenticated_access_is_denied_with_envelope():
    response = APIClient().get("/api/v1/protected/")
    body = response.json()
    assert response.status_code in (401, 403)
    assert body["success"] is False
    assert body["data"] is None
    assert body["message"]


def test_validation_errors_use_field_detail_format():
    response = APIClient().post("/api/v1/invalid/", {}, format="json")
    body = response.json()
    assert response.status_code == 400
    assert body == {
        "success": False,
        "data": None,
        "message": "Unable to process your request",
        "errors": [{"field": "message", "detail": "Message cannot be empty", "code": "invalid"}],
    }


def test_unhandled_errors_return_safe_500_without_internal_details():
    client = APIClient(raise_request_exception=False)
    response = client.get("/api/v1/boom/")
    text = response.content.decode()
    assert response.status_code == 500
    assert response.json()["success"] is False
    assert "hunter2" not in text and "RuntimeError" not in text and "Traceback" not in text

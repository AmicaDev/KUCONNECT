import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_ok_returns_envelope():
    response = APIClient().get("/api/v1/health/")
    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] == "ok"
    assert body["data"]["cache"] == "ok"
    assert body["errors"] == []


@pytest.mark.django_db
def test_health_reports_degraded_without_leaking_details(monkeypatch):
    monkeypatch.setattr("apps.core.views._check_database", lambda: "error")
    response = APIClient().get("/api/v1/health/")
    body = response.json()
    assert response.status_code == 503
    assert body["success"] is False
    assert body["data"]["status"] == "degraded"
    assert "Traceback" not in response.content.decode()


@pytest.mark.django_db
def test_health_is_not_throttled(settings):
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {"anon": "1/min", "user": "1/min"},
    }
    client = APIClient()
    assert all(client.get("/api/v1/health/").status_code == 200 for _ in range(5))


@pytest.mark.django_db
def test_unknown_api_path_returns_json_404():
    response = APIClient().get("/api/v1/does-not-exist/")
    assert response.status_code == 404
    assert response.json()["success"] is False


@pytest.mark.django_db
def test_request_id_header_is_set_and_safe_incoming_id_is_kept():
    client = APIClient()
    assert client.get("/api/v1/health/")["X-Request-ID"]
    assert client.get("/api/v1/health/", HTTP_X_REQUEST_ID="abc-123")["X-Request-ID"] == "abc-123"
    bad = client.get("/api/v1/health/", HTTP_X_REQUEST_ID="bad id\r\ninjected")["X-Request-ID"]
    assert bad != "bad id\r\ninjected" and len(bad) == 32

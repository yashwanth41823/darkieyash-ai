import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings
from backend.app.main import app


def test_health_returns_healthy(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "application": "Darkiey AI"}
    assert "X-Request-ID" in response.headers


def test_unknown_route_returns_404(client):
    response = client.get("/does-not-exist")

    assert response.status_code == 404


def test_crash_does_not_leak_details(client):
    def crash():
        raise RuntimeError("secret internal detail")

    app.add_api_route("/test-crash", crash)

    response = client.get("/test-crash")

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "secret internal detail" not in response.text


def test_app_env_is_required(monkeypatch):
    monkeypatch.delenv("APP_ENV")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
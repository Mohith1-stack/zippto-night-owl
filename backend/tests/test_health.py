from fastapi.testclient import TestClient
from app.main import app
from app.services import health_service

client = TestClient(app)


def test_health_endpoint_connected(monkeypatch):
    monkeypatch.setattr(
        health_service,
        "check_database_connection",
        lambda: ("connected", "PostgreSQL 18.0"),
    )
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert "PostgreSQL" in body["database_detail"]


def test_health_endpoint_degraded_when_db_down(monkeypatch):
    monkeypatch.setattr(
        health_service,
        "check_database_connection",
        lambda: ("disconnected", "connection refused"),
    )
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["database"] == "disconnected"


def test_unknown_route_returns_404():
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404

"""Tests for root and health endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_read_root() -> None:
    """Verify the root endpoint returns service metadata."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "hr-nexus-backend"
    assert data["docs"] == "/docs"


def test_health_check() -> None:
    """Verify the v1 health endpoint returns status ok."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "hr-nexus-backend",
        "version": "0.1.0",
        "environment": "development",
    }

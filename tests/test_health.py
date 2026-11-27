"""Tests for root, service health, and PostgreSQL health endpoints."""

from unittest.mock import patch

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


def test_health_check_connected() -> None:
    """Verify the v1 health endpoint reports connected database status."""
    with patch(
        "app.api.v1.endpoints.health.check_database_connection",
        return_value=(True, None),
    ):
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "hr-nexus-backend",
        "version": "0.1.0",
        "environment": "development",
        "database": "connected",
        "database_name": "hr_nexus_db",
    }


def test_database_health_check_connected() -> None:
    """Verify the dedicated database health endpoint returns 200 when connected."""
    with patch(
        "app.api.v1.endpoints.health.check_database_connection",
        return_value=(True, None),
    ):
        response = client.get("/api/v1/health/db")

    assert response.status_code == 200
    assert response.json() == {
        "status": "connected",
        "database": "hr_nexus_db",
        "detail": None,
    }


def test_database_health_check_disconnected() -> None:
    """Verify the dedicated database health endpoint returns 503 when disconnected."""
    with patch(
        "app.api.v1.endpoints.health.check_database_connection",
        return_value=(False, "connection refused"),
    ):
        response = client.get("/api/v1/health/db")

    assert response.status_code == 503
    assert response.json() == {
        "status": "disconnected",
        "database": "hr_nexus_db",
        "detail": "connection refused",
    }

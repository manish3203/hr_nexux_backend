"""Health check endpoints."""

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.db.session import check_database_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def health_check() -> HealthResponse:
    """Return current service metadata and PostgreSQL connection status."""
    settings = get_settings()
    is_connected, _ = check_database_connection()
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database="connected" if is_connected else "disconnected",
        database_name=settings.POSTGRES_DB,
    )


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    summary="PostgreSQL database health check",
)
def database_health_check(response: Response) -> DatabaseHealthResponse:
    """Verify live PostgreSQL connectivity and return 503 if unavailable."""
    settings = get_settings()
    is_connected, error = check_database_connection()
    if not is_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DatabaseHealthResponse(
        status="connected" if is_connected else "disconnected",
        database=settings.POSTGRES_DB,
        detail=error,
    )

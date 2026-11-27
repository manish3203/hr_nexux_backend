"""Health check response schemas."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Schema returned by the service health endpoint."""

    status: str
    service: str
    version: str
    environment: str
    database: str
    database_name: str


class DatabaseHealthResponse(BaseModel):
    """Schema returned by the PostgreSQL database health endpoint."""

    status: str
    database: str
    detail: str | None = None

"""Health check response schema."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Schema returned by the service health endpoint."""

    status: str
    service: str
    version: str
    environment: str

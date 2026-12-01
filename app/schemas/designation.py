"""Pydantic schemas for designation endpoints."""

from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class CreateDesignationRequest(BaseModel):
    """ADMIN/HR payload to create a designation in their company."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    level: str | None = Field(default=None, max_length=50)


class UpdateDesignationRequest(BaseModel):
    """ADMIN/HR payload to update a designation's title, description, level, or status."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    level: str | None = Field(default=None, max_length=50)
    is_active: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("is_active", "isActive"),
    )


class DesignationResponse(BaseModel):
    """Public designation representation."""

    id: int
    companyId: int
    title: str
    description: str | None = None
    level: str | None = None
    isActive: bool
    createdAt: datetime | None = None


class DesignationListResponse(BaseModel):
    """Paginated response returned by GET /designations."""

    items: list[DesignationResponse]
    total: int
    limit: int
    offset: int


class DesignationDeleteResponse(BaseModel):
    """Response returned after soft-deleting a designation."""

    designation: DesignationResponse
    message: str

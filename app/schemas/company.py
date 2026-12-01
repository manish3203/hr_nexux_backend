"""Pydantic schemas for company endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UpdateCompanyRequest(BaseModel):
    """ADMIN payload to update own company details."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    address: str | None = None
    website: str | None = Field(default=None, max_length=255)


class CompanyDetailsResponse(BaseModel):
    """Public company details response."""

    id: int
    name: str
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    website: str | None = None
    isActive: bool
    createdAt: datetime | None = None
    updatedAt: datetime | None = None

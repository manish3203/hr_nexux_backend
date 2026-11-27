"""Pydantic schemas for authentication endpoints."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RoleSummary(BaseModel):
    """Public role representation."""

    id: int
    name: str
    description: str | None = None


class CompanySummary(BaseModel):
    """Public company representation."""

    id: int
    name: str
    email: str | None = None
    isActive: bool


class UserSummary(BaseModel):
    """Public user representation excluding sensitive authentication internals."""

    id: int
    employeeId: int
    companyId: int
    username: str | None = None
    email: str | None = None
    isActive: bool
    mustChangePassword: bool
    roles: list[str]


class RegisterCompanyRequest(BaseModel):
    """Public company registration payload (strictly forbids role selection)."""

    model_config = ConfigDict(extra="forbid")

    companyName: str = Field(..., min_length=1, max_length=150)
    companyEmail: EmailStr
    firstName: str = Field(..., min_length=1, max_length=100)
    lastName: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=1, max_length=128)


class LoginRequest(BaseModel):
    """Public login payload."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Authenticated password change payload."""

    model_config = ConfigDict(extra="forbid")

    oldPassword: str = Field(..., min_length=1, max_length=128)
    newPassword: str = Field(..., min_length=1, max_length=128)


class RegisterCompanyResponse(BaseModel):
    """Response returned after successful company and admin registration."""

    accessToken: str
    tokenType: str = "bearer"
    mustChangePassword: bool = False
    user: UserSummary
    company: CompanySummary


class LoginResponse(BaseModel):
    """Response returned after successful login."""

    accessToken: str
    tokenType: str = "bearer"
    tokenScope: str
    mustChangePassword: bool
    user: UserSummary


class ChangePasswordResponse(BaseModel):
    """Response returned after a successful password change."""

    accessToken: str
    tokenType: str = "bearer"
    mustChangePassword: bool = False
    user: UserSummary

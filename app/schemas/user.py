"""Pydantic schemas for user management, role assignment, and /me endpoints."""

from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import RoleSummary, UserSummary


class EmployeeSummary(BaseModel):
    """Public employee representation."""

    id: int
    companyId: int
    employeeCode: str | None = None
    firstName: str
    lastName: str
    email: str | None = None
    phone: str | None = None
    joiningDate: date


class CreateUserRequest(BaseModel):
    """Admin/HR payload to provision an employee and user account."""

    model_config = ConfigDict(extra="ignore")

    firstName: str = Field(..., min_length=1, max_length=100)
    lastName: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    employeeCode: str | None = Field(default=None, max_length=30)
    joiningDate: date


class CreateUserResponse(BaseModel):
    """Response returned once after creating an employee and user with temporary password."""

    user: UserSummary
    employee: EmployeeSummary
    temporaryPassword: str


class UserListItem(BaseModel):
    """Single item in the company user listing."""

    user: UserSummary
    employee: EmployeeSummary


class UserListResponse(BaseModel):
    """Paginated response returned by GET /users."""

    items: list[UserListItem]
    total: int
    limit: int
    offset: int


class UserStatusResponse(BaseModel):
    """Response returned after activating or deactivating a user."""

    user: UserSummary
    message: str


class ResetPasswordResponse(BaseModel):
    """Response returned once after resetting a user's password."""

    user: UserSummary
    temporaryPassword: str


class AssignRoleRequest(BaseModel):
    """Payload to assign a role to a user within the same company."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(..., min_length=1, max_length=50)


class UserRolesResponse(BaseModel):
    """Response returned after modifying a user's roles."""

    userId: int
    companyId: int
    roles: list[RoleSummary]


class RoleListResponse(BaseModel):
    """Response returned by GET /roles."""

    roles: list[RoleSummary]


class MeResponse(BaseModel):
    """Response returned by GET /me."""

    user: UserSummary
    employee: EmployeeSummary
    companyId: int
    roles: list[RoleSummary]

"""Pydantic schema package exports."""

from app.schemas.auth import (
    ChangePasswordRequest,
    ChangePasswordResponse,
    CompanySummary,
    LoginRequest,
    LoginResponse,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    RoleSummary,
    TokenStatusResponse,
    UserSummary,
)
from app.schemas.common import ErrorResponse
from app.schemas.company import CompanyDetailsResponse, UpdateCompanyRequest
from app.schemas.department import (
    CreateDepartmentRequest,
    DepartmentDeleteResponse,
    DepartmentEmployeesResponse,
    DepartmentListResponse,
    DepartmentResponse,
    UpdateDepartmentRequest,
)
from app.schemas.health import DatabaseHealthResponse, HealthResponse
from app.schemas.user import (
    AssignRoleRequest,
    CreateUserRequest,
    CreateUserResponse,
    EmployeeSummary,
    MeResponse,
    ResetPasswordResponse,
    RoleListResponse,
    UserListItem,
    UserListResponse,
    UserRolesResponse,
    UserStatusResponse,
)

__all__ = [
    "AssignRoleRequest",
    "ChangePasswordRequest",
    "ChangePasswordResponse",
    "CompanyDetailsResponse",
    "CompanySummary",
    "CreateDepartmentRequest",
    "CreateUserRequest",
    "CreateUserResponse",
    "DatabaseHealthResponse",
    "DepartmentDeleteResponse",
    "DepartmentEmployeesResponse",
    "DepartmentListResponse",
    "DepartmentResponse",
    "EmployeeSummary",
    "ErrorResponse",
    "HealthResponse",
    "LoginRequest",
    "LoginResponse",
    "MeResponse",
    "RegisterCompanyRequest",
    "RegisterCompanyResponse",
    "ResetPasswordResponse",
    "RoleListResponse",
    "RoleSummary",
    "TokenStatusResponse",
    "UpdateCompanyRequest",
    "UpdateDepartmentRequest",
    "UserListItem",
    "UserListResponse",
    "UserRolesResponse",
    "UserStatusResponse",
    "UserSummary",
]

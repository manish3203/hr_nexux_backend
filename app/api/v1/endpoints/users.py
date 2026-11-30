"""User provisioning, listing, status lifecycle, password reset, and role management endpoints."""

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import get_user_service
from app.core.guards import ROLE_ADMIN, ROLE_HR, require_roles
from app.core.security import TokenPayload
from app.schemas.auth import RoleSummary, UserSummary
from app.schemas.user import (
    AssignRoleRequest,
    CreateUserRequest,
    CreateUserResponse,
    EmployeeSummary,
    ResetPasswordResponse,
    UserListItem,
    UserListResponse,
    UserRolesResponse,
    UserStatusResponse,
)
from app.services.auth_service import UserDTO
from app.services.user_service import CreateUserCommand, EmployeeDTO, RoleDTO, UserService

router = APIRouter(prefix="/users", tags=["Users"])


def _to_user_summary(dto: UserDTO) -> UserSummary:
    return UserSummary(
        id=dto.id,
        employeeId=dto.employee_id,
        companyId=dto.company_id,
        username=dto.username,
        email=dto.email,
        isActive=dto.is_active,
        mustChangePassword=dto.must_change_password,
        roles=dto.roles,
    )


def _to_employee_summary(dto: EmployeeDTO) -> EmployeeSummary:
    return EmployeeSummary(
        id=dto.id,
        companyId=dto.company_id,
        employeeCode=dto.employee_code,
        firstName=dto.first_name,
        lastName=dto.last_name,
        email=dto.email,
        phone=dto.phone,
        joiningDate=dto.joining_date,
    )


def _to_role_summary(dto: RoleDTO) -> RoleSummary:
    return RoleSummary(id=dto.id, name=dto.name, description=dto.description)


@router.get(
    "",
    response_model=UserListResponse,
    status_code=status.HTTP_200_OK,
    summary="List users in the caller's company",
)
def list_users(
    isActive: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    user_service: UserService = Depends(get_user_service),
) -> UserListResponse:
    """List paginated users within the caller's company (ADMIN or HR only)."""
    result = user_service.list_users(
        company_id=principal.company_id,
        is_active=isActive,
        limit=limit,
        offset=offset,
    )
    return UserListResponse(
        items=[
            UserListItem(
                user=_to_user_summary(item.user),
                employee=_to_employee_summary(item.employee),
            )
            for item in result.items
        ],
        total=result.total,
        limit=result.limit,
        offset=result.offset,
    )


@router.post(
    "",
    response_model=CreateUserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an employee and user with a one-time temporary password",
)
def create_user(
    body: CreateUserRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    user_service: UserService = Depends(get_user_service),
) -> CreateUserResponse:
    """Create a user within the caller's company (ADMIN or HR only)."""
    result = user_service.create_user(
        company_id=principal.company_id,
        cmd=CreateUserCommand(
            first_name=body.firstName,
            last_name=body.lastName,
            email=str(body.email),
            phone=body.phone,
            employee_code=body.employeeCode,
            joining_date=body.joiningDate,
        ),
    )
    return CreateUserResponse(
        user=_to_user_summary(result.user),
        employee=_to_employee_summary(result.employee),
        temporaryPassword=result.temporary_password,
    )


@router.put(
    "/{user_id}/deactivate",
    response_model=UserStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate a user in the same company",
)
def deactivate_user(
    user_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN)),
    user_service: UserService = Depends(get_user_service),
) -> UserStatusResponse:
    """Deactivate a user account within the caller's company (ADMIN only)."""
    user_dto = user_service.deactivate_user(
        company_id=principal.company_id,
        actor_user_id=principal.user_id,
        target_user_id=user_id,
    )
    return UserStatusResponse(
        user=_to_user_summary(user_dto),
        message="User deactivated successfully",
    )


@router.put(
    "/{user_id}/activate",
    response_model=UserStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Activate a user in the same company",
)
def activate_user(
    user_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN)),
    user_service: UserService = Depends(get_user_service),
) -> UserStatusResponse:
    """Activate a user account within the caller's company (ADMIN only)."""
    user_dto = user_service.activate_user(
        company_id=principal.company_id,
        actor_user_id=principal.user_id,
        target_user_id=user_id,
    )
    return UserStatusResponse(
        user=_to_user_summary(user_dto),
        message="User activated successfully",
    )


@router.post(
    "/{user_id}/reset-password",
    response_model=ResetPasswordResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset a user's password to a one-time temporary password",
)
def reset_password(
    user_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    user_service: UserService = Depends(get_user_service),
) -> ResetPasswordResponse:
    """Generate a new temporary password for a same-company user (ADMIN or HR)."""
    result = user_service.reset_password(
        company_id=principal.company_id,
        actor_user_id=principal.user_id,
        actor_roles=principal.roles,
        target_user_id=user_id,
    )
    return ResetPasswordResponse(
        user=_to_user_summary(result.user),
        temporaryPassword=result.temporary_password,
    )


@router.post(
    "/{user_id}/roles",
    response_model=UserRolesResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign a role to a user in the same company",
)
def assign_role(
    user_id: int,
    body: AssignRoleRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN)),
    user_service: UserService = Depends(get_user_service),
) -> UserRolesResponse:
    """Assign an additional role to a same-company user (ADMIN only)."""
    result = user_service.assign_role(
        company_id=principal.company_id,
        target_user_id=user_id,
        role_name=body.role,
    )
    return UserRolesResponse(
        userId=result.user_id,
        companyId=result.company_id,
        roles=[_to_role_summary(r) for r in result.roles],
    )


@router.delete(
    "/{user_id}/roles/{role_id}",
    response_model=UserRolesResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove a role from a user in the same company",
)
def remove_role(
    user_id: int,
    role_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN)),
    user_service: UserService = Depends(get_user_service),
) -> UserRolesResponse:
    """Remove a role from a same-company user (ADMIN only)."""
    result = user_service.remove_role(
        company_id=principal.company_id,
        target_user_id=user_id,
        role_id=role_id,
    )
    return UserRolesResponse(
        userId=result.user_id,
        companyId=result.company_id,
        roles=[_to_role_summary(r) for r in result.roles],
    )

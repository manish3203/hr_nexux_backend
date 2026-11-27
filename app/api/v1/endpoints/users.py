"""User provisioning and role management HTTP endpoints."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_user_service
from app.core.guards import ROLE_ADMIN, ROLE_HR, require_roles
from app.core.security import TokenPayload
from app.schemas.auth import RoleSummary, UserSummary
from app.schemas.user import (
    AssignRoleRequest,
    CreateUserRequest,
    CreateUserResponse,
    EmployeeSummary,
    UserRolesResponse,
)
from app.services.user_service import CreateUserCommand, UserService

router = APIRouter(prefix="/users", tags=["Users"])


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
        user=UserSummary(
            id=result.user.id,
            employeeId=result.user.employee_id,
            companyId=result.user.company_id,
            username=result.user.username,
            email=result.user.email,
            isActive=result.user.is_active,
            mustChangePassword=result.user.must_change_password,
            roles=result.user.roles,
        ),
        employee=EmployeeSummary(
            id=result.employee.id,
            companyId=result.employee.company_id,
            employeeCode=result.employee.employee_code,
            firstName=result.employee.first_name,
            lastName=result.employee.last_name,
            email=result.employee.email,
            phone=result.employee.phone,
            joiningDate=result.employee.joining_date,
        ),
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
        roles=[
            RoleSummary(id=r.id, name=r.name, description=r.description)
            for r in result.roles
        ],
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
        roles=[
            RoleSummary(id=r.id, name=r.name, description=r.description)
            for r in result.roles
        ],
    )

"""Current authenticated user profile endpoint."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_user_service
from app.core.guards import get_current_principal
from app.core.security import TokenPayload
from app.schemas.auth import RoleSummary, UserSummary
from app.schemas.user import EmployeeSummary, MeResponse
from app.services.user_service import UserService

router = APIRouter(tags=["Me"])


@router.get(
    "/me",
    response_model=MeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated user, employee, and role profile",
)
def get_me(
    principal: TokenPayload = Depends(get_current_principal),
    user_service: UserService = Depends(get_user_service),
) -> MeResponse:
    """Return authenticated user profile scoped to the token's company."""
    result = user_service.get_me(
        company_id=principal.company_id,
        user_id=principal.user_id,
    )
    return MeResponse(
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
        companyId=result.company_id,
        roles=[
            RoleSummary(id=r.id, name=r.name, description=r.description)
            for r in result.roles
        ],
    )

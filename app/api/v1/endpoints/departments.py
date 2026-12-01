"""Department CRUD, soft-delete, and member-listing HTTP endpoints."""

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import get_department_service
from app.core.guards import ROLE_ADMIN, ROLE_HR, get_current_principal, require_roles
from app.core.security import TokenPayload
from app.schemas.department import (
    CreateDepartmentRequest,
    DepartmentDeleteResponse,
    DepartmentEmployeesResponse,
    DepartmentListResponse,
    DepartmentResponse,
    UpdateDepartmentRequest,
)
from app.schemas.user import EmployeeSummary
from app.services.department_service import DepartmentDTO, DepartmentService

router = APIRouter(prefix="/departments", tags=["Departments"])


def _to_department_response(dto: DepartmentDTO) -> DepartmentResponse:
    return DepartmentResponse(
        id=dto.id,
        companyId=dto.company_id,
        name=dto.name,
        description=dto.description,
        isActive=dto.is_active,
        createdAt=dto.created_at,
        updatedAt=dto.updated_at,
    )


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new department (ADMIN, HR)",
)
def create_department(
    body: CreateDepartmentRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentResponse:
    """Create a department within the caller's company."""
    result = department_service.create_department(
        company_id=principal.company_id,
        name=body.name,
        description=body.description,
    )
    return _to_department_response(result)


@router.get(
    "",
    response_model=DepartmentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List departments in the caller's company",
)
def list_departments(
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: TokenPayload = Depends(get_current_principal),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentListResponse:
    """List departments scoped to the caller's company with optional search and active filters."""
    result = department_service.list_departments(
        company_id=principal.company_id,
        search=search,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return DepartmentListResponse(
        items=[_to_department_response(item) for item in result.items],
        total=result.total,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{department_id}",
    response_model=DepartmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get department details",
)
def get_department(
    department_id: int,
    principal: TokenPayload = Depends(get_current_principal),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentResponse:
    """Fetch a single department within the caller's company."""
    result = department_service.get_department(
        company_id=principal.company_id,
        department_id=department_id,
    )
    return _to_department_response(result)


@router.put(
    "/{department_id}",
    response_model=DepartmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a department (ADMIN, HR)",
)
def update_department(
    department_id: int,
    body: UpdateDepartmentRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentResponse:
    """Update department name, description, and active status."""
    result = department_service.update_department(
        company_id=principal.company_id,
        department_id=department_id,
        name=body.name,
        description=body.description,
        is_active=body.is_active,
    )
    return _to_department_response(result)


@router.delete(
    "/{department_id}",
    response_model=DepartmentDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a department (ADMIN, HR)",
)
def delete_department(
    department_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentDeleteResponse:
    """Soft-delete a department if no active employees are assigned."""
    result = department_service.soft_delete_department(
        company_id=principal.company_id,
        department_id=department_id,
    )
    return DepartmentDeleteResponse(
        department=_to_department_response(result),
        message="Department deactivated successfully",
    )


@router.get(
    "/{department_id}/employees",
    response_model=DepartmentEmployeesResponse,
    status_code=status.HTTP_200_OK,
    summary="List employees assigned to a department",
)
def list_department_employees(
    department_id: int,
    principal: TokenPayload = Depends(get_current_principal),
    department_service: DepartmentService = Depends(get_department_service),
) -> DepartmentEmployeesResponse:
    """List employees assigned to the given department in the caller's company."""
    employees = department_service.list_department_employees(
        company_id=principal.company_id,
        department_id=department_id,
    )
    return DepartmentEmployeesResponse(
        departmentId=department_id,
        companyId=principal.company_id,
        employees=[
            EmployeeSummary(
                id=emp.id,
                companyId=emp.company_id,
                employeeCode=emp.employee_code,
                firstName=emp.first_name,
                lastName=emp.last_name,
                email=emp.email,
                phone=emp.phone,
                joiningDate=emp.joining_date,
            )
            for emp in employees
        ],
    )

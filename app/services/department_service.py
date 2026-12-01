"""Department management business logic."""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.errors import (
    DepartmentHasEmployeesError,
    DuplicateDepartmentError,
    ResourceNotFoundError,
)
from app.core.logging import get_logger
from app.models.organization import Department
from app.repositories.interfaces import UnitOfWorkProtocol
from app.services.user_service import EmployeeDTO, _to_employee_dto

logger = get_logger("services.departments")


@dataclass(frozen=True, slots=True)
class DepartmentDTO:
    """Safe department output DTO."""

    id: int
    company_id: int
    name: str
    description: str | None
    is_active: bool
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True, slots=True)
class DepartmentListResult:
    """Paginated list of departments within a company."""

    items: list[DepartmentDTO]
    total: int
    limit: int
    offset: int


def _to_department_dto(department: Department) -> DepartmentDTO:
    return DepartmentDTO(
        id=department.id,
        company_id=department.company_id,
        name=department.name,
        description=department.description,
        is_active=bool(department.is_active),
        created_at=department.created_at,
        updated_at=department.updated_at,
    )


class DepartmentService:
    """Encapsulates tenant-scoped department CRUD, soft deletion, and member listing."""

    def __init__(self, uow: UnitOfWorkProtocol) -> None:
        self._uow = uow

    def create_department(
        self,
        *,
        company_id: int,
        name: str,
        description: str | None = None,
    ) -> DepartmentDTO:
        """Create a department in the caller's company, enforcing unique (company_id, name)."""
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Department name cannot be blank")

        if (
            self._uow.departments.get_by_company_and_name(company_id, normalized_name)
            is not None
        ):
            raise DuplicateDepartmentError()

        with self._uow:
            department = self._uow.departments.create(
                company_id=company_id,
                name=normalized_name,
                description=description.strip() if description else None,
            )

        logger.info(
            "Created department_id=%s company_id=%s", department.id, company_id
        )
        return _to_department_dto(department)

    def list_departments(
        self,
        *,
        company_id: int,
        search: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DepartmentListResult:
        """List departments for the caller's company with optional search and status filter."""
        rows, total = self._uow.departments.list_by_company(
            company_id,
            search=search,
            is_active=is_active,
            limit=limit,
            offset=offset,
        )
        return DepartmentListResult(
            items=[_to_department_dto(d) for d in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_department(self, *, company_id: int, department_id: int) -> DepartmentDTO:
        """Fetch a single department scoped to the caller's company."""
        department = self._uow.departments.get_by_id_and_company(
            department_id, company_id
        )
        if department is None:
            raise ResourceNotFoundError("Department not found")
        return _to_department_dto(department)

    def update_department(
        self,
        *,
        company_id: int,
        department_id: int,
        name: str,
        description: str | None = None,
        is_active: bool | None = None,
    ) -> DepartmentDTO:
        """Update department name, description, and optional active status."""
        department = self._uow.departments.get_by_id_and_company(
            department_id, company_id
        )
        if department is None:
            raise ResourceNotFoundError("Department not found")

        normalized_name = name.strip()
        existing = self._uow.departments.get_by_company_and_name(
            company_id, normalized_name
        )
        if existing is not None and existing.id != department.id:
            raise DuplicateDepartmentError()

        with self._uow:
            department.name = normalized_name
            department.description = description.strip() if description else None
            if is_active is not None:
                department.is_active = is_active
            department.updated_at = datetime.now(UTC).replace(tzinfo=None)
            self._uow.departments.save(department)

        logger.info(
            "Updated department_id=%s company_id=%s", department.id, company_id
        )
        return _to_department_dto(department)

    def soft_delete_department(
        self, *, company_id: int, department_id: int
    ) -> DepartmentDTO:
        """Soft-delete a department unless active employees are assigned."""
        department = self._uow.departments.get_by_id_and_company(
            department_id, company_id
        )
        if department is None:
            raise ResourceNotFoundError("Department not found")

        active_count = self._uow.employees.count_active_by_department(
            department_id, company_id
        )
        if active_count > 0:
            raise DepartmentHasEmployeesError()

        with self._uow:
            department.is_active = False
            department.updated_at = datetime.now(UTC).replace(tzinfo=None)
            self._uow.departments.save(department)

        logger.info(
            "Soft-deleted department_id=%s company_id=%s", department.id, company_id
        )
        return _to_department_dto(department)

    def list_department_employees(
        self, *, company_id: int, department_id: int
    ) -> list[EmployeeDTO]:
        """List employees assigned to a department within the caller's company."""
        department = self._uow.departments.get_by_id_and_company(
            department_id, company_id
        )
        if department is None:
            raise ResourceNotFoundError("Department not found")

        employees = self._uow.employees.list_by_department_and_company(
            department_id, company_id
        )
        return [_to_employee_dto(emp) for emp in employees]

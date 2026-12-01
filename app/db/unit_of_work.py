"""SQLAlchemy Unit-of-Work managing transaction boundaries across repositories."""

from types import TracebackType

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    DomainError,
    DuplicateDepartmentError,
    DuplicateEmailError,
    DuplicateEmployeeCodeError,
    DuplicateUsernameError,
    RoleAlreadyAssignedError,
)
from app.repositories.company_repository import CompanyRepository
from app.repositories.department_repository import DepartmentRepository
from app.repositories.designation_repository import DesignationRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.role_repository import RoleRepository
from app.repositories.user_repository import UserRepository


class SqlAlchemyUnitOfWork:
    """Coordinates multiple repository operations inside a single SQLAlchemy transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.companies = CompanyRepository(session)
        self.departments = DepartmentRepository(session)
        self.designations = DesignationRepository(session)
        self.employees = EmployeeRepository(session)
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollback()
            return
        try:
            self.commit()
        except IntegrityError as exc:
            self.rollback()
            raise _map_integrity_error(exc) from exc

    def commit(self) -> None:
        """Commit the current transaction."""
        self._session.commit()

    def rollback(self) -> None:
        """Roll back the current transaction."""
        self._session.rollback()


def _map_integrity_error(exc: IntegrityError) -> DomainError:
    """Translate database unique-constraint errors into domain errors."""
    detail = str(exc.orig or exc).lower()
    if "uq_companies_email" in detail or "uq_employees_company_email" in detail or "uq_users_email" in detail:
        return DuplicateEmailError()
    if "uq_users_username" in detail:
        return DuplicateUsernameError()
    if "uq_employees_company_code" in detail:
        return DuplicateEmployeeCodeError()
    if "uq_departments_company_name" in detail:
        return DuplicateDepartmentError()
    if "uq_user_roles" in detail:
        return RoleAlreadyAssignedError()
    return DomainError("Database integrity constraint violated", code="INTEGRITY_ERROR", status_code=409)

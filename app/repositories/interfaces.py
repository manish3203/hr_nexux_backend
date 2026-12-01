"""Repository and Unit-of-Work protocol interfaces for dependency injection."""

from datetime import date
from types import TracebackType
from typing import Protocol

from app.models.auth import Role, User, UserRole
from app.models.company import Company
from app.models.employee import Employee
from app.models.organization import Department, Designation


class CompanyRepositoryProtocol(Protocol):
    """Data-access contract for companies."""

    def get_by_id(self, company_id: int) -> Company | None: ...
    def get_by_email(self, email: str) -> Company | None: ...
    def create(self, *, name: str, email: str) -> Company: ...
    def save(self, company: Company) -> Company: ...


class EmployeeRepositoryProtocol(Protocol):
    """Data-access contract for employees."""

    def get_by_id(self, employee_id: int) -> Employee | None: ...
    def get_by_id_and_company(self, employee_id: int, company_id: int) -> Employee | None: ...
    def get_by_company_and_email(self, company_id: int, email: str) -> Employee | None: ...
    def get_by_company_and_code(self, company_id: int, employee_code: str) -> Employee | None: ...
    def list_by_department_and_company(
        self, department_id: int, company_id: int
    ) -> list[Employee]: ...
    def count_active_by_department(
        self, department_id: int, company_id: int
    ) -> int: ...
    def count_active_by_designation(
        self, designation_id: int, company_id: int
    ) -> int: ...
    def create(
        self,
        *,
        company_id: int,
        first_name: str,
        last_name: str,
        email: str,
        joining_date: date,
        phone: str | None = None,
        employee_code: str | None = None,
    ) -> Employee: ...


class UserRepositoryProtocol(Protocol):
    """Data-access contract for users."""

    def get_by_email(self, email: str) -> User | None: ...
    def get_by_username(self, username: str) -> User | None: ...
    def get_by_id_and_company(self, user_id: int, company_id: int) -> User | None: ...
    def list_by_company(
        self,
        company_id: int,
        *,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[User, Employee]], int]: ...
    def create(
        self,
        *,
        employee_id: int,
        username: str,
        email: str,
        password_hash: str,
        must_change_password: bool,
    ) -> User: ...
    def save(self, user: User) -> User: ...


class RoleRepositoryProtocol(Protocol):
    """Data-access contract for roles and user_roles."""

    def get_by_name(self, name: str) -> Role | None: ...
    def get_by_id(self, role_id: int) -> Role | None: ...
    def list_all(self) -> list[Role]: ...
    def get_user_roles(self, user_id: int) -> list[Role]: ...
    def get_roles_for_users(self, user_ids: list[int]) -> dict[int, list[Role]]: ...
    def has_user_role(self, user_id: int, role_id: int) -> bool: ...
    def assign_role(self, user_id: int, role_id: int) -> UserRole: ...
    def remove_role(self, user_id: int, role_id: int) -> None: ...
    def count_company_users_with_role(self, company_id: int, role_name: str) -> int: ...
    def count_active_company_users_with_role(
        self, company_id: int, role_name: str
    ) -> int: ...


class DepartmentRepositoryProtocol(Protocol):
    """Data-access contract for departments."""

    def get_by_id_and_company(
        self, department_id: int, company_id: int
    ) -> Department | None: ...
    def get_by_company_and_name(
        self, company_id: int, name: str
    ) -> Department | None: ...
    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Department], int]: ...
    def create(
        self,
        *,
        company_id: int,
        name: str,
        description: str | None = None,
    ) -> Department: ...
    def save(self, department: Department) -> Department: ...


class DesignationRepositoryProtocol(Protocol):
    """Data-access contract for designations."""

    def get_by_id_and_company(
        self, designation_id: int, company_id: int
    ) -> Designation | None: ...
    def get_by_company_and_title(
        self, company_id: int, title: str
    ) -> Designation | None: ...
    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        level: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Designation], int]: ...
    def create(
        self,
        *,
        company_id: int,
        title: str,
        description: str | None = None,
        level: str | None = None,
    ) -> Designation: ...
    def save(self, designation: Designation) -> Designation: ...


class UnitOfWorkProtocol(Protocol):
    """Transaction boundary coordinating repository operations."""

    companies: CompanyRepositoryProtocol
    departments: DepartmentRepositoryProtocol
    designations: DesignationRepositoryProtocol
    employees: EmployeeRepositoryProtocol
    users: UserRepositoryProtocol
    roles: RoleRepositoryProtocol

    def __enter__(self) -> "UnitOfWorkProtocol": ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...

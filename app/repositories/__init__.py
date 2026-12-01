"""Repository package exports."""

from app.repositories.company_repository import CompanyRepository
from app.repositories.department_repository import DepartmentRepository
from app.repositories.designation_repository import DesignationRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.interfaces import (
    CompanyRepositoryProtocol,
    DepartmentRepositoryProtocol,
    DesignationRepositoryProtocol,
    EmployeeRepositoryProtocol,
    RoleRepositoryProtocol,
    UnitOfWorkProtocol,
    UserRepositoryProtocol,
)
from app.repositories.role_repository import RoleRepository
from app.repositories.user_repository import UserRepository

__all__ = [
    "CompanyRepository",
    "CompanyRepositoryProtocol",
    "DepartmentRepository",
    "DepartmentRepositoryProtocol",
    "DesignationRepository",
    "DesignationRepositoryProtocol",
    "EmployeeRepository",
    "EmployeeRepositoryProtocol",
    "RoleRepository",
    "RoleRepositoryProtocol",
    "UnitOfWorkProtocol",
    "UserRepository",
    "UserRepositoryProtocol",
]

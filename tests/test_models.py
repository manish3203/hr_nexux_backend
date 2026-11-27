"""Tests verifying all HR Nexus database table definitions."""

from sqlalchemy import inspect

from app.db.base import Base
from app.models import (
    Company,
    Department,
    Designation,
    Employee,
    EmployeeAddress,
    EmployeeDocument,
    Role,
    User,
    UserRole,
)


def test_all_tables_registered() -> None:
    """Verify all module table names are registered in SQLAlchemy metadata."""
    expected_tables = {
        "companies",
        "departments",
        "designations",
        "employees",
        "employee_addresses",
        "employee_documents",
        "roles",
        "users",
        "user_roles",
    }
    assert expected_tables.issubset(Base.metadata.tables.keys())


def test_organization_tables_schema() -> None:
    """Verify companies, departments, and designations match the DBML spec."""
    companies = Company.__table__
    assert list(companies.columns.keys()) == [
        "id",
        "name",
        "email",
        "phone",
        "address",
        "website",
        "is_active",
        "created_at",
        "updated_at",
    ]
    assert companies.c.name.nullable is False
    assert {c.name for c in companies.constraints if c.name} >= {"uq_companies_email"}

    departments = Department.__table__
    assert list(departments.columns.keys()) == [
        "id",
        "company_id",
        "name",
        "description",
        "is_active",
        "created_at",
        "updated_at",
    ]
    assert departments.c.company_id.nullable is False
    assert departments.c.name.nullable is False
    assert {fk.target_fullname for fk in departments.foreign_keys} == {"companies.id"}
    assert {c.name for c in departments.constraints if c.name} >= {
        "uq_departments_company_name"
    }

    designations = Designation.__table__
    assert list(designations.columns.keys()) == [
        "id",
        "company_id",
        "title",
        "description",
        "level",
        "is_active",
        "created_at",
    ]
    assert designations.c.company_id.nullable is False
    assert designations.c.title.nullable is False
    assert {fk.target_fullname for fk in designations.foreign_keys} == {"companies.id"}


def test_employee_tables_schema() -> None:
    """Verify employees, employee_addresses, and employee_documents match the DBML spec."""
    employees = Employee.__table__
    assert list(employees.columns.keys()) == [
        "id",
        "company_id",
        "employee_code",
        "first_name",
        "last_name",
        "email",
        "phone",
        "gender",
        "date_of_birth",
        "joining_date",
        "department_id",
        "designation_id",
        "reporting_manager_id",
        "employment_type",
        "employment_status",
        "created_at",
        "updated_at",
    ]
    assert employees.c.company_id.nullable is False
    assert employees.c.first_name.nullable is False
    assert employees.c.last_name.nullable is False
    assert employees.c.joining_date.nullable is False
    assert {fk.target_fullname for fk in employees.foreign_keys} == {
        "companies.id",
        "departments.id",
        "designations.id",
        "employees.id",
    }
    assert {c.name for c in employees.constraints if c.name} >= {
        "uq_employees_company_code",
        "uq_employees_company_email",
    }

    addresses = EmployeeAddress.__table__
    assert list(addresses.columns.keys()) == [
        "id",
        "employee_id",
        "address_type",
        "address_line1",
        "address_line2",
        "city",
        "state",
        "country",
        "postal_code",
    ]
    assert addresses.c.employee_id.nullable is False
    assert {fk.target_fullname for fk in addresses.foreign_keys} == {"employees.id"}

    documents = EmployeeDocument.__table__
    assert list(documents.columns.keys()) == [
        "id",
        "employee_id",
        "document_type",
        "document_name",
        "file_url",
        "uploaded_at",
    ]
    assert documents.c.employee_id.nullable is False
    assert {fk.target_fullname for fk in documents.foreign_keys} == {"employees.id"}


def test_auth_tables_schema() -> None:
    """Verify roles, users, and user_roles match the DBML spec."""
    roles = Role.__table__
    assert list(roles.columns.keys()) == ["id", "name", "description"]
    assert roles.c.id.primary_key is True
    assert roles.c.id.nullable is False
    assert {c.name for c in roles.constraints if c.name} >= {"uq_roles_name"}

    users = User.__table__
    assert list(users.columns.keys()) == [
        "id",
        "employee_id",
        "username",
        "email",
        "password_hash",
        "is_active",
        "last_login_at",
        "created_at",
    ]
    assert users.c.id.primary_key is True
    assert users.c.id.nullable is False
    assert users.c.employee_id.nullable is False
    assert {fk.target_fullname for fk in users.foreign_keys} == {"employees.id"}
    assert {c.name for c in users.constraints if c.name} >= {
        "uq_users_employee",
        "uq_users_username",
        "uq_users_email",
    }

    user_roles = UserRole.__table__
    assert list(user_roles.columns.keys()) == ["id", "user_id", "role_id", "assigned_at"]
    assert user_roles.c.id.primary_key is True
    assert user_roles.c.id.nullable is False
    assert user_roles.c.user_id.nullable is False
    assert user_roles.c.role_id.nullable is False
    assert {fk.target_fullname for fk in user_roles.foreign_keys} == {
        "users.id",
        "roles.id",
    }
    assert {c.name for c in user_roles.constraints if c.name} >= {"uq_user_roles"}
    assert inspect(UserRole).mapper.class_ is UserRole

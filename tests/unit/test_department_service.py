"""Unit tests for DepartmentService using fake repositories."""

from datetime import date

import pytest

from app.core.errors import (
    DepartmentHasEmployeesError,
    DuplicateDepartmentError,
    ResourceNotFoundError,
)
from app.services.auth_service import AuthService, RegisterCompanyCommand
from app.services.department_service import DepartmentService
from app.services.user_service import CreateUserCommand, UserService
from tests.unit.fakes import FakeUnitOfWork
from tests.unit.test_auth_service import make_test_settings


def test_department_crud_filters_and_tenant_isolation() -> None:
    """Verify create, duplicate 409 per company, search/is_active filters, update, and isolation."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    dept_service = DepartmentService(uow=uow)

    comp_a = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company A",
            company_email="a@companya.com",
            first_name="Alice",
            last_name="A",
            email="alice@companya.com",
            username="alice_a",
            password="Password123",
        )
    )
    comp_b = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company B",
            company_email="b@companyb.com",
            first_name="Bob",
            last_name="B",
            email="bob@companyb.com",
            username="bob_b",
            password="Password123",
        )
    )
    assert comp_a.company is not None and comp_b.company is not None

    eng = dept_service.create_department(
        company_id=comp_a.company.id,
        name="Engineering",
        description="Product development",
    )
    assert eng.name == "Engineering"
    assert eng.is_active is True

    # Blank name rejected
    with pytest.raises(ValueError):
        dept_service.create_department(company_id=comp_a.company.id, name="   ")

    # Duplicate name (case-insensitive) in same company -> DuplicateDepartmentError
    with pytest.raises(DuplicateDepartmentError):
        dept_service.create_department(
            company_id=comp_a.company.id,
            name="engineering",
        )

    # Same name in Company B succeeds
    eng_b = dept_service.create_department(
        company_id=comp_b.company.id,
        name="Engineering",
        description="Company B Eng",
    )
    assert eng_b.company_id == comp_b.company.id

    dept_service.create_department(
        company_id=comp_a.company.id,
        name="People Ops",
        description="Human resources",
    )

    # Search & list scoped to Company A
    found = dept_service.list_departments(
        company_id=comp_a.company.id,
        search="product",
        is_active=True,
    )
    assert found.total == 1
    assert found.items[0].id == eng.id

    # Cross-tenant get/update fail with ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError):
        dept_service.get_department(company_id=comp_a.company.id, department_id=eng_b.id)
    with pytest.raises(ResourceNotFoundError):
        dept_service.update_department(
            company_id=comp_a.company.id,
            department_id=eng_b.id,
            name="Nope",
        )

    # Update duplicate name blocked; updating self succeeds
    with pytest.raises(DuplicateDepartmentError):
        dept_service.update_department(
            company_id=comp_a.company.id,
            department_id=eng.id,
            name="People Ops",
        )

    updated = dept_service.update_department(
        company_id=comp_a.company.id,
        department_id=eng.id,
        name="Platform Engineering",
        description="Core platform",
        is_active=False,
    )
    assert updated.name == "Platform Engineering"
    assert updated.is_active is False

    inactive_only = dept_service.list_departments(
        company_id=comp_a.company.id, is_active=False
    )
    assert inactive_only.total == 1


def test_department_soft_delete_and_employee_guard() -> None:
    """Block soft delete when active employees are assigned; allow once deactivated."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    user_service = UserService(uow=uow, settings=settings)
    dept_service = DepartmentService(uow=uow)

    comp = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company A",
            company_email="a@companya.com",
            first_name="Alice",
            last_name="A",
            email="alice@companya.com",
            username="alice_a",
            password="Password123",
        )
    )
    assert comp.company is not None

    dept = dept_service.create_department(
        company_id=comp.company.id,
        name="Engineering",
    )
    emp_user = user_service.create_user(
        company_id=comp.company.id,
        cmd=CreateUserCommand(
            first_name="Dev",
            last_name="One",
            email="dev@companya.com",
            joining_date=date(2026, 12, 1),
        ),
    )

    # Assign employee to department
    emp_record = uow.employees.get_by_id(emp_user.employee.id)
    assert emp_record is not None
    emp_record.department_id = dept.id

    members = dept_service.list_department_employees(
        company_id=comp.company.id,
        department_id=dept.id,
    )
    assert len(members) == 1
    assert members[0].email == "dev@companya.com"

    # Active employee blocks soft delete
    with pytest.raises(DepartmentHasEmployeesError):
        dept_service.soft_delete_department(
            company_id=comp.company.id, department_id=dept.id
        )

    # Deactivating the employee's user allows soft delete
    user_service.deactivate_user(
        company_id=comp.company.id,
        actor_user_id=comp.user.id,
        target_user_id=emp_user.user.id,
    )
    deleted = dept_service.soft_delete_department(
        company_id=comp.company.id, department_id=dept.id
    )
    assert deleted.is_active is False

    # Missing department errors
    with pytest.raises(ResourceNotFoundError):
        dept_service.soft_delete_department(
            company_id=comp.company.id, department_id=9999
        )
    with pytest.raises(ResourceNotFoundError):
        dept_service.list_department_employees(
            company_id=comp.company.id, department_id=9999
        )

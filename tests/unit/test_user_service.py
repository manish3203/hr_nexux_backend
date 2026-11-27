"""Unit tests for UserService: temporary passwords, role rules, last-admin, tenant isolation."""

from datetime import date

import pytest

from app.core.errors import (
    DuplicateEmailError,
    DuplicateEmployeeCodeError,
    ForbiddenRoleChangeError,
    ResourceNotFoundError,
    RoleAlreadyAssignedError,
)
from app.core.security import validate_password_policy, verify_password
from app.services.auth_service import AuthService, RegisterCompanyCommand
from app.services.user_service import CreateUserCommand, UserService
from tests.unit.fakes import FakeUnitOfWork
from tests.unit.test_auth_service import make_test_settings


def test_create_user_generates_temp_password_and_hashes_it() -> None:
    """Creating a user generates a 12-char policy-compliant temp password and hashes it."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    user_service = UserService(uow=uow, settings=settings)

    reg = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Acme",
            company_email="hr@acme.com",
            first_name="Alice",
            last_name="Admin",
            email="alice@acme.com",
            username="alice",
            password="Password123",
        )
    )
    assert reg.company is not None

    created = user_service.create_user(
        company_id=reg.company.id,
        cmd=CreateUserCommand(
            first_name="John",
            last_name="Doe",
            email="john@acme.com",
            phone="1234567890",
            employee_code="EMP001",
            joining_date=date(2026, 11, 1),
        ),
    )

    assert len(created.temporary_password) == 12
    validate_password_policy(created.temporary_password)
    assert created.user.must_change_password is True
    assert created.user.roles == ["EMPLOYEE"]

    stored = uow.users.get_by_email("john@acme.com")
    assert stored is not None
    assert stored.password_hash != created.temporary_password
    assert verify_password(created.temporary_password, stored.password_hash) is True

    with pytest.raises(DuplicateEmailError):
        user_service.create_user(
            company_id=reg.company.id,
            cmd=CreateUserCommand(
                first_name="John2",
                last_name="Doe",
                email="john@acme.com",
                employee_code="EMP002",
                joining_date=date(2026, 11, 1),
            ),
        )

    with pytest.raises(DuplicateEmployeeCodeError):
        user_service.create_user(
            company_id=reg.company.id,
            cmd=CreateUserCommand(
                first_name="Jane",
                last_name="Doe",
                email="jane@acme.com",
                employee_code="EMP001",
                joining_date=date(2026, 11, 1),
            ),
        )


def test_role_rules_last_admin_employee_and_tenant_isolation() -> None:
    """Enforces EMPLOYEE permanence, last-ADMIN protection, and company isolation."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    user_service = UserService(uow=uow, settings=settings)

    comp_a = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company A",
            company_email="a@companya.com",
            first_name="Admin",
            last_name="A",
            email="admin@companya.com",
            username="admin_a",
            password="Password123",
        )
    )
    comp_b = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company B",
            company_email="b@companyb.com",
            first_name="Admin",
            last_name="B",
            email="admin@companyb.com",
            username="admin_b",
            password="Password123",
        )
    )
    assert comp_a.company is not None and comp_b.company is not None

    # Cannot remove EMPLOYEE or last ADMIN from Admin A
    admin_role = uow.roles.get_by_name("ADMIN")
    employee_role = uow.roles.get_by_name("EMPLOYEE")
    assert admin_role is not None and employee_role is not None

    with pytest.raises(ForbiddenRoleChangeError):
        user_service.remove_role(
            company_id=comp_a.company.id,
            target_user_id=comp_a.user.id,
            role_id=employee_role.id,
        )

    with pytest.raises(ForbiddenRoleChangeError):
        user_service.remove_role(
            company_id=comp_a.company.id,
            target_user_id=comp_a.user.id,
            role_id=admin_role.id,
        )

    # Create user in Company A, assign HR and ADMIN, then removing ADMIN from one works
    emp_user = user_service.create_user(
        company_id=comp_a.company.id,
        cmd=CreateUserCommand(
            first_name="Second",
            last_name="User",
            email="second@companya.com",
            joining_date=date(2026, 11, 2),
        ),
    )

    assigned = user_service.assign_role(
        company_id=comp_a.company.id,
        target_user_id=emp_user.user.id,
        role_name="hr",
    )
    assert {r.name for r in assigned.roles} == {"EMPLOYEE", "HR"}

    with pytest.raises(RoleAlreadyAssignedError):
        user_service.assign_role(
            company_id=comp_a.company.id,
            target_user_id=emp_user.user.id,
            role_name="HR",
        )

    user_service.assign_role(
        company_id=comp_a.company.id,
        target_user_id=emp_user.user.id,
        role_name="ADMIN",
    )
    # Now Company A has 2 ADMINs, so removing ADMIN from emp_user succeeds
    after_remove = user_service.remove_role(
        company_id=comp_a.company.id,
        target_user_id=emp_user.user.id,
        role_id=admin_role.id,
    )
    assert {r.name for r in after_remove.roles} == {"EMPLOYEE", "HR"}

    # Company A cannot touch Company B's user
    with pytest.raises(ResourceNotFoundError):
        user_service.assign_role(
            company_id=comp_a.company.id,
            target_user_id=comp_b.user.id,
            role_name="HR",
        )
    with pytest.raises(ResourceNotFoundError):
        user_service.get_me(
            company_id=comp_a.company.id,
            user_id=comp_b.user.id,
        )

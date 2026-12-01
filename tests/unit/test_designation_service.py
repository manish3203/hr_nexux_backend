"""Unit tests for DesignationService using fake repositories."""

from datetime import date

import pytest

from app.core.errors import (
    DesignationInUseError,
    DomainError,
    DuplicateDesignationError,
    ResourceNotFoundError,
)
from app.services.auth_service import AuthService, RegisterCompanyCommand
from app.services.designation_service import DesignationService
from app.services.user_service import CreateUserCommand, UserService
from tests.unit.fakes import FakeUnitOfWork
from tests.unit.test_auth_service import make_test_settings


def test_designation_crud_filters_and_uniqueness() -> None:
    """Verify create, in-code unique (company_id, title), filters, update, and isolation."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    desig_service = DesignationService(uow=uow)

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

    swe = desig_service.create_designation(
        company_id=comp_a.company.id,
        title="Software Engineer",
        description="Backend & API development",
        level="L3",
    )
    assert swe.title == "Software Engineer"
    assert swe.level == "L3"
    assert swe.is_active is True

    # Blank title rejected
    with pytest.raises(DomainError) as blank_exc:
        desig_service.create_designation(company_id=comp_a.company.id, title="   ")
    assert blank_exc.value.status_code == 422

    # Duplicate title (case-insensitive) in same company -> 409
    with pytest.raises(DuplicateDesignationError):
        desig_service.create_designation(
            company_id=comp_a.company.id,
            title="software engineer",
            level="L4",
        )

    # Same title allowed in Company B
    swe_b = desig_service.create_designation(
        company_id=comp_b.company.id,
        title="Software Engineer",
        level="L3",
    )
    assert swe_b.company_id == comp_b.company.id

    desig_service.create_designation(
        company_id=comp_a.company.id,
        title="Senior Software Engineer",
        description="Tech leadership",
        level="L4",
    )

    # Filters: search, level, is_active
    by_level = desig_service.list_designations(
        company_id=comp_a.company.id,
        search="software",
        level="l4",
        is_active=True,
    )
    assert by_level.total == 1
    assert by_level.items[0].title == "Senior Software Engineer"

    # Cross-tenant get/update fail with ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError):
        desig_service.get_designation(
            company_id=comp_a.company.id, designation_id=swe_b.id
        )
    with pytest.raises(ResourceNotFoundError):
        desig_service.update_designation(
            company_id=comp_a.company.id, designation_id=swe_b.id, title="Other"
        )

    # Duplicate on update blocked; updating self succeeds
    with pytest.raises(DuplicateDesignationError):
        desig_service.update_designation(
            company_id=comp_a.company.id,
            designation_id=swe.id,
            title="Senior Software Engineer",
        )

    updated = desig_service.update_designation(
        company_id=comp_a.company.id,
        designation_id=swe.id,
        title="Software Engineer II",
        description="Updated role",
        level="L3+",
        is_active=False,
    )
    assert updated.title == "Software Engineer II"
    assert updated.level == "L3+"
    assert updated.is_active is False


def test_designation_soft_delete_blocks_when_in_use() -> None:
    """Soft delete fails with DesignationInUseError while active employees hold it."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    user_service = UserService(uow=uow, settings=settings)
    desig_service = DesignationService(uow=uow)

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

    desig = desig_service.create_designation(
        company_id=comp.company.id,
        title="Product Manager",
        level="M1",
    )
    emp_user = user_service.create_user(
        company_id=comp.company.id,
        cmd=CreateUserCommand(
            first_name="PM",
            last_name="One",
            email="pm@companya.com",
            joining_date=date(2026, 12, 1),
        ),
    )

    emp_record = uow.employees.get_by_id(emp_user.employee.id)
    assert emp_record is not None
    emp_record.designation_id = desig.id

    with pytest.raises(DesignationInUseError):
        desig_service.soft_delete_designation(
            company_id=comp.company.id, designation_id=desig.id
        )

    # Deactivating user allows soft delete
    user_service.deactivate_user(
        company_id=comp.company.id,
        actor_user_id=comp.user.id,
        target_user_id=emp_user.user.id,
    )
    deleted = desig_service.soft_delete_designation(
        company_id=comp.company.id, designation_id=desig.id
    )
    assert deleted.is_active is False

    with pytest.raises(ResourceNotFoundError):
        desig_service.soft_delete_designation(
            company_id=comp.company.id, designation_id=9999
        )

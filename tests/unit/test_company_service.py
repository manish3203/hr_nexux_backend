"""Unit tests for CompanyService using fake repositories."""

import pytest

from app.core.errors import DuplicateEmailError, ResourceNotFoundError
from app.services.auth_service import AuthService, RegisterCompanyCommand
from app.services.company_service import CompanyService, UpdateCompanyCommand
from tests.unit.fakes import FakeUnitOfWork
from tests.unit.test_auth_service import make_test_settings


def test_get_and_update_company_success_and_duplicate_email() -> None:
    """Verify company lookup, updating all profile fields, same-email update, and 409 conflict."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    auth_service = AuthService(uow=uow, settings=settings)
    company_service = CompanyService(uow=uow)

    comp_a = auth_service.register_company(
        RegisterCompanyCommand(
            company_name="Company A",
            company_email="hr@companya.com",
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
            company_email="hr@companyb.com",
            first_name="Bob",
            last_name="B",
            email="bob@companyb.com",
            username="bob_b",
            password="Password123",
        )
    )
    assert comp_a.company is not None and comp_b.company is not None

    fetched = company_service.get_company(company_id=comp_a.company.id)
    assert fetched.name == "Company A"
    assert fetched.email == "hr@companya.com"

    # Keeping own email while updating fields succeeds
    updated_same_email = company_service.update_company(
        company_id=comp_a.company.id,
        cmd=UpdateCompanyCommand(
            name="Company A Global",
            email="HR@CompanyA.com",
            phone="555-0101",
            address="123 Main St",
            website="https://companya.com",
        ),
    )
    assert updated_same_email.name == "Company A Global"
    assert updated_same_email.email == "hr@companya.com"
    assert updated_same_email.phone == "555-0101"
    assert updated_same_email.address == "123 Main St"
    assert updated_same_email.website == "https://companya.com"

    # Using another company's email fails with DuplicateEmailError
    with pytest.raises(DuplicateEmailError):
        company_service.update_company(
            company_id=comp_a.company.id,
            cmd=UpdateCompanyCommand(
                name="Company A Global",
                email="hr@companyb.com",
            ),
        )

    # Non-existent company fails with ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError):
        company_service.get_company(company_id=9999)
    with pytest.raises(ResourceNotFoundError):
        company_service.update_company(
            company_id=9999,
            cmd=UpdateCompanyCommand(name="Ghost"),
        )

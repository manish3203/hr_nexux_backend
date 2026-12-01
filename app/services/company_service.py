"""Company profile management business logic."""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.errors import DuplicateEmailError, ResourceNotFoundError
from app.core.logging import get_logger
from app.models.company import Company
from app.repositories.interfaces import UnitOfWorkProtocol

logger = get_logger("services.company")


@dataclass(frozen=True, slots=True)
class UpdateCompanyCommand:
    """Service input for updating own company details."""

    name: str
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    website: str | None = None


@dataclass(frozen=True, slots=True)
class CompanyDetailsDTO:
    """Safe company output DTO."""

    id: int
    name: str
    email: str | None
    phone: str | None
    address: str | None
    website: str | None
    is_active: bool
    created_at: datetime | None
    updated_at: datetime | None


def _to_company_details_dto(company: Company) -> CompanyDetailsDTO:
    return CompanyDetailsDTO(
        id=company.id,
        name=company.name,
        email=company.email,
        phone=company.phone,
        address=company.address,
        website=company.website,
        is_active=bool(company.is_active),
        created_at=company.created_at,
        updated_at=company.updated_at,
    )


class CompanyService:
    """Encapsulates tenant-scoped company retrieval and ADMIN updates."""

    def __init__(self, uow: UnitOfWorkProtocol) -> None:
        self._uow = uow

    def get_company(self, *, company_id: int) -> CompanyDetailsDTO:
        """Return details for the caller's own company."""
        company = self._uow.companies.get_by_id(company_id)
        if company is None:
            raise ResourceNotFoundError("Company not found")
        return _to_company_details_dto(company)

    def update_company(
        self,
        *,
        company_id: int,
        cmd: UpdateCompanyCommand,
    ) -> CompanyDetailsDTO:
        """Update caller's company profile while enforcing unique email across companies."""
        company = self._uow.companies.get_by_id(company_id)
        if company is None:
            raise ResourceNotFoundError("Company not found")

        normalized_email = cmd.email.strip().lower() if cmd.email else None
        if normalized_email is not None:
            existing = self._uow.companies.get_by_email(normalized_email)
            if existing is not None and existing.id != company.id:
                raise DuplicateEmailError("Company email is already registered")

        with self._uow:
            company.name = cmd.name.strip()
            company.email = normalized_email
            company.phone = cmd.phone.strip() if cmd.phone else None
            company.address = cmd.address.strip() if cmd.address else None
            company.website = cmd.website.strip() if cmd.website else None
            company.updated_at = datetime.now(UTC).replace(tzinfo=None)
            self._uow.companies.save(company)

        logger.info("Updated company_id=%s", company.id)
        return _to_company_details_dto(company)

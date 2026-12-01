"""SQLAlchemy repository for companies."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.company import Company


class CompanyRepository:
    """Parameterized SQLAlchemy data-access operations for companies."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, company_id: int) -> Company | None:
        """Fetch a company by primary key."""
        return self._session.scalar(select(Company).where(Company.id == company_id))

    def get_by_email(self, email: str) -> Company | None:
        """Fetch a company by email address."""
        return self._session.scalar(select(Company).where(Company.email == email))

    def create(self, *, name: str, email: str) -> Company:
        """Persist a new company and flush to populate its generated id."""
        company = Company(name=name, email=email, is_active=True)
        self._session.add(company)
        self._session.flush()
        return company

    def save(self, company: Company) -> Company:
        """Stage modifications on an existing company and flush."""
        self._session.add(company)
        self._session.flush()
        return company

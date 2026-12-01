"""SQLAlchemy repository for designations."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.organization import Designation


class DesignationRepository:
    """Parameterized SQLAlchemy data-access operations for designations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id_and_company(
        self, designation_id: int, company_id: int
    ) -> Designation | None:
        """Fetch a designation strictly scoped by company_id."""
        return self._session.scalar(
            select(Designation).where(
                Designation.id == designation_id,
                Designation.company_id == company_id,
            )
        )

    def get_by_company_and_title(
        self, company_id: int, title: str
    ) -> Designation | None:
        """Fetch a designation by company_id and case-insensitive title."""
        return self._session.scalar(
            select(Designation).where(
                Designation.company_id == company_id,
                func.lower(Designation.title) == title.lower(),
            )
        )

    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        level: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Designation], int]:
        """List paginated designations for a company with search, level, and active filters."""
        filters = [Designation.company_id == company_id]
        if is_active is not None:
            filters.append(Designation.is_active.is_(is_active))
        if level:
            filters.append(func.lower(Designation.level) == level.strip().lower())
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Designation.title.ilike(pattern),
                    Designation.description.ilike(pattern),
                )
            )

        total = int(
            self._session.scalar(
                select(func.count(Designation.id)).where(*filters)
            )
            or 0
        )
        rows = list(
            self._session.scalars(
                select(Designation)
                .where(*filters)
                .order_by(Designation.id)
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return rows, total

    def create(
        self,
        *,
        company_id: int,
        title: str,
        description: str | None = None,
        level: str | None = None,
    ) -> Designation:
        """Persist a new designation and flush to populate its generated id."""
        designation = Designation(
            company_id=company_id,
            title=title,
            description=description,
            level=level,
            is_active=True,
        )
        self._session.add(designation)
        self._session.flush()
        return designation

    def save(self, designation: Designation) -> Designation:
        """Stage modifications on an existing designation and flush."""
        self._session.add(designation)
        self._session.flush()
        return designation

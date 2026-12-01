"""SQLAlchemy repository for departments."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.organization import Department


class DepartmentRepository:
    """Parameterized SQLAlchemy data-access operations for departments."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id_and_company(
        self, department_id: int, company_id: int
    ) -> Department | None:
        """Fetch a department strictly scoped by company_id."""
        return self._session.scalar(
            select(Department).where(
                Department.id == department_id,
                Department.company_id == company_id,
            )
        )

    def get_by_company_and_name(
        self, company_id: int, name: str
    ) -> Department | None:
        """Fetch a department by company_id and case-insensitive name."""
        return self._session.scalar(
            select(Department).where(
                Department.company_id == company_id,
                func.lower(Department.name) == name.lower(),
            )
        )

    def list_by_company(
        self,
        company_id: int,
        *,
        search: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Department], int]:
        """List paginated departments for a company with optional search and active filter."""
        filters = [Department.company_id == company_id]
        if is_active is not None:
            filters.append(Department.is_active.is_(is_active))
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Department.name.ilike(pattern),
                    Department.description.ilike(pattern),
                )
            )

        total = int(
            self._session.scalar(
                select(func.count(Department.id)).where(*filters)
            )
            or 0
        )
        rows = list(
            self._session.scalars(
                select(Department)
                .where(*filters)
                .order_by(Department.id)
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return rows, total

    def create(
        self,
        *,
        company_id: int,
        name: str,
        description: str | None = None,
    ) -> Department:
        """Persist a new department and flush to populate its generated id."""
        department = Department(
            company_id=company_id,
            name=name,
            description=description,
            is_active=True,
        )
        self._session.add(department)
        self._session.flush()
        return department

    def save(self, department: Department) -> Department:
        """Stage modifications on an existing department and flush."""
        self._session.add(department)
        self._session.flush()
        return department

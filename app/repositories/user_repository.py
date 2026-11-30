"""SQLAlchemy repository for users."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.employee import Employee


class UserRepository:
    """Parameterized SQLAlchemy data-access operations for users."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_email(self, email: str) -> User | None:
        """Fetch a user by email address."""
        return self._session.scalar(select(User).where(User.email == email))

    def get_by_username(self, username: str) -> User | None:
        """Fetch a user by username."""
        return self._session.scalar(select(User).where(User.username == username))

    def get_by_id_and_company(self, user_id: int, company_id: int) -> User | None:
        """Fetch a user scoped strictly to a company via employees.company_id."""
        stmt = (
            select(User)
            .join(Employee, User.employee_id == Employee.id)
            .where(User.id == user_id, Employee.company_id == company_id)
        )
        return self._session.scalar(stmt)

    def list_by_company(
        self,
        company_id: int,
        *,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[User, Employee]], int]:
        """Fetch paginated (User, Employee) pairs strictly scoped by company_id."""
        filters = [Employee.company_id == company_id]
        if is_active is not None:
            filters.append(User.is_active.is_(is_active))

        count_stmt = (
            select(func.count(User.id))
            .join(Employee, User.employee_id == Employee.id)
            .where(*filters)
        )
        total = int(self._session.scalar(count_stmt) or 0)

        rows_stmt = (
            select(User, Employee)
            .join(Employee, User.employee_id == Employee.id)
            .where(*filters)
            .order_by(User.id)
            .limit(limit)
            .offset(offset)
        )
        rows = [(row[0], row[1]) for row in self._session.execute(rows_stmt).all()]
        return rows, total

    def create(
        self,
        *,
        employee_id: int,
        username: str,
        email: str,
        password_hash: str,
        must_change_password: bool,
    ) -> User:
        """Persist a new user and flush to populate its generated id."""
        user = User(
            employee_id=employee_id,
            username=username,
            email=email,
            password_hash=password_hash,
            is_active=True,
            must_change_password=must_change_password,
            failed_login_attempts=0,
        )
        self._session.add(user)
        self._session.flush()
        return user

    def save(self, user: User) -> User:
        """Stage modifications on an existing user and flush."""
        self._session.add(user)
        self._session.flush()
        return user

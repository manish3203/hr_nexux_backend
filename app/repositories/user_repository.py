"""SQLAlchemy repository for users."""

from sqlalchemy import select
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

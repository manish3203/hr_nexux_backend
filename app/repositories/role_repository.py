"""SQLAlchemy repository for roles and user_roles."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.auth import Role, User, UserRole
from app.models.employee import Employee


class RoleRepository:
    """Parameterized SQLAlchemy data-access operations for roles and user_roles."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_name(self, name: str) -> Role | None:
        """Fetch a role by name."""
        return self._session.scalar(select(Role).where(Role.name == name))

    def get_by_id(self, role_id: int) -> Role | None:
        """Fetch a role by primary key."""
        return self._session.scalar(select(Role).where(Role.id == role_id))

    def list_all(self) -> list[Role]:
        """Return all system roles ordered by id."""
        return list(self._session.scalars(select(Role).order_by(Role.id)).all())

    def get_user_roles(self, user_id: int) -> list[Role]:
        """Return all Role records assigned to a user, ordered by id."""
        stmt = (
            select(Role)
            .join(UserRole, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
            .order_by(Role.id)
        )
        return list(self._session.scalars(stmt).all())

    def get_roles_for_users(self, user_ids: list[int]) -> dict[int, list[Role]]:
        """Batch-fetch roles mapped by user_id to prevent N+1 queries."""
        if not user_ids:
            return {}
        stmt = (
            select(UserRole.user_id, Role)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id.in_(user_ids))
            .order_by(UserRole.user_id, Role.id)
        )
        mapping: dict[int, list[Role]] = {uid: [] for uid in user_ids}
        for uid, role in self._session.execute(stmt).all():
            mapping.setdefault(uid, []).append(role)
        return mapping

    def has_user_role(self, user_id: int, role_id: int) -> bool:
        """Check whether a user currently holds a given role."""
        stmt = select(UserRole.id).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        return self._session.scalar(stmt) is not None

    def assign_role(self, user_id: int, role_id: int) -> UserRole:
        """Assign a role to a user."""
        user_role = UserRole(user_id=user_id, role_id=role_id)
        self._session.add(user_role)
        self._session.flush()
        return user_role

    def remove_role(self, user_id: int, role_id: int) -> None:
        """Remove a role assignment from a user."""
        stmt = delete(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        self._session.execute(stmt)
        self._session.flush()

    def count_company_users_with_role(self, company_id: int, role_name: str) -> int:
        """Count distinct users in a company holding a given role."""
        stmt = (
            select(func.count(func.distinct(UserRole.user_id)))
            .join(Role, UserRole.role_id == Role.id)
            .join(User, UserRole.user_id == User.id)
            .join(Employee, User.employee_id == Employee.id)
            .where(Employee.company_id == company_id, Role.name == role_name)
        )
        return int(self._session.scalar(stmt) or 0)

    def count_active_company_users_with_role(
        self, company_id: int, role_name: str
    ) -> int:
        """Count distinct active users in a company holding a given role."""
        stmt = (
            select(func.count(func.distinct(UserRole.user_id)))
            .join(Role, UserRole.role_id == Role.id)
            .join(User, UserRole.user_id == User.id)
            .join(Employee, User.employee_id == Employee.id)
            .where(
                Employee.company_id == company_id,
                Role.name == role_name,
                User.is_active.is_(True),
            )
        )
        return int(self._session.scalar(stmt) or 0)

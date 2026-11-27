"""Tests verifying the 5 scoped Auth module database table definitions."""

from sqlalchemy import inspect

from app.db.base import Base
from app.models import Company, Employee, Role, User, UserRole


def test_scoped_tables_registered() -> None:
    """Verify exact auth-scoped table names are registered in SQLAlchemy metadata."""
    assert set(Base.metadata.tables.keys()) == {
        "companies",
        "employees",
        "roles",
        "users",
        "user_roles",
    }


def test_users_security_columns_present() -> None:
    """Verify users includes must_change_password, failed_login_attempts, and locked_until."""
    users = User.__table__
    assert list(users.columns.keys()) == [
        "id",
        "employee_id",
        "username",
        "email",
        "password_hash",
        "is_active",
        "last_login_at",
        "created_at",
        "must_change_password",
        "failed_login_attempts",
        "locked_until",
    ]
    assert users.c.must_change_password.nullable is False
    assert users.c.failed_login_attempts.nullable is False
    assert users.c.locked_until.nullable is True
    assert {fk.target_fullname for fk in users.foreign_keys} == {"employees.id"}
    assert inspect(Company).mapper.class_ is Company
    assert inspect(Employee).mapper.class_ is Employee
    assert inspect(Role).mapper.class_ is Role
    assert inspect(UserRole).mapper.class_ is UserRole

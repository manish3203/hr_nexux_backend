"""Database table creation and default role seeding utilities."""

from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

import app.models  # noqa: F401 - ensures all ORM models are registered on Base.metadata
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.auth import Role

DEFAULT_ROLES: list[tuple[str, str]] = [
    ("ADMIN", "System administrator with full access"),
    ("HR", "Human resources management access"),
    ("MANAGER", "Team and department manager access"),
    ("EMPLOYEE", "Standard employee self-service access"),
]


def _ensure_users_employee_fk() -> None:
    """Attach the users.employee_id -> employees.id foreign key if missing."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names() or "employees" not in inspector.get_table_names():
        return

    existing_fks = inspector.get_foreign_keys("users")
    has_employee_fk = any(
        fk.get("referred_table") == "employees"
        and fk.get("constrained_columns") == ["employee_id"]
        for fk in existing_fks
    )
    if not has_employee_fk:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE users "
                    "ADD CONSTRAINT fk_users_employee_id "
                    "FOREIGN KEY (employee_id) REFERENCES employees (id)"
                )
            )


def seed_roles(db: Session) -> list[str]:
    """Insert default roles if they do not already exist and return inserted names."""
    existing_names = set(db.scalars(select(Role.name)).all())
    inserted: list[str] = []

    for role_name, description in DEFAULT_ROLES:
        if role_name not in existing_names:
            db.add(Role(name=role_name, description=description))
            inserted.append(role_name)

    if inserted:
        db.commit()
    return inserted


def init_db() -> list[str]:
    """Create all registered database tables and seed default roles."""
    Base.metadata.create_all(bind=engine)
    _ensure_users_employee_fk()
    with SessionLocal() as db:
        return seed_roles(db)


if __name__ == "__main__":
    created_roles = init_db()
    print(f"Tables ensured. Newly seeded roles: {created_roles}")

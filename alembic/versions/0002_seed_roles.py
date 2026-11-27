"""Seed default system roles (ADMIN, HR, MANAGER, EMPLOYEE).

Revision ID: 0002_seed_roles
Revises: 0001_create_auth_tables
Create Date: 2026-11-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_seed_roles"
down_revision: Union[str, Sequence[str], None] = "0001_create_auth_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_ROLES = [
    ("ADMIN", "System administrator with full company access"),
    ("HR", "Human resources management access"),
    ("MANAGER", "Team and department manager access"),
    ("EMPLOYEE", "Standard employee self-service access"),
]


def upgrade() -> None:
    """Insert default system roles idempotently."""
    conn = op.get_bind()
    for name, description in DEFAULT_ROLES:
        conn.execute(
            sa.text(
                "INSERT INTO roles (name, description) VALUES (:name, :description) "
                "ON CONFLICT (name) DO NOTHING"
            ),
            {"name": name, "description": description},
        )


def downgrade() -> None:
    """Remove seeded default system roles."""
    conn = op.get_bind()
    conn.execute(
        sa.text("DELETE FROM roles WHERE name IN ('ADMIN', 'HR', 'MANAGER', 'EMPLOYEE')")
    )

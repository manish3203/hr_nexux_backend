"""SQLAlchemy ORM models for leave management and holidays."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LeaveType(Base):
    """ORM model for the leave_types table."""

    __tablename__ = "leave_types"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id", name="fk_leave_types_company"),
        nullable=False,
    )
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_paid: Mapped[bool | None] = mapped_column(
        Boolean,
        default=True,
        server_default=text("TRUE"),
        nullable=True,
    )
    is_active: Mapped[bool | None] = mapped_column(
        Boolean,
        default=True,
        server_default=text("TRUE"),
        nullable=True,
    )


class LeaveBalance(Base):
    """ORM model for the leave_balances table."""

    __tablename__ = "leave_balances"
    __table_args__ = (
        UniqueConstraint(
            "employee_id", "leave_type_id", "year", name="uq_leave_balances"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_leave_balances_employee"),
        nullable=False,
    )
    leave_type_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("leave_types.id", name="fk_leave_balances_type"),
        nullable=False,
    )
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allocated_days: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    used_days: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2),
        default=Decimal("0"),
        server_default=text("0"),
        nullable=True,
    )
    carried_forward_days: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2),
        default=Decimal("0"),
        server_default=text("0"),
        nullable=True,
    )


class LeaveRequest(Base):
    """ORM model for the leave_requests table."""

    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_leave_requests_employee"),
        nullable=False,
    )
    leave_type_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("leave_types.id", name="fk_leave_requests_type"),
        nullable=False,
    )
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    total_days: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class LeaveApproval(Base):
    """ORM model for the leave_approvals table."""

    __tablename__ = "leave_approvals"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    leave_request_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("leave_requests.id", name="fk_leave_approvals_request"),
        nullable=False,
    )
    approver_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_leave_approvals_approver"),
        nullable=False,
    )
    action: Mapped[str | None] = mapped_column(String(30), nullable=True)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Holiday(Base):
    """ORM model for the holidays table."""

    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id", name="fk_holidays_company"),
        nullable=False,
    )
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    holiday_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool | None] = mapped_column(
        Boolean,
        default=True,
        server_default=text("TRUE"),
        nullable=True,
    )

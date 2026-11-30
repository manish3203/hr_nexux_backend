"""SQLAlchemy ORM models for attendance, attendance_breaks, and attendance_corrections."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Attendance(Base):
    """ORM model for the attendance table."""

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_emp_date"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_attendance_employee"),
        nullable=False,
    )
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    check_out: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_work_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class AttendanceBreak(Base):
    """ORM model for the attendance_breaks table."""

    __tablename__ = "attendance_breaks"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    attendance_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("attendance.id", name="fk_breaks_attendance"),
        nullable=False,
    )
    break_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    break_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    break_type: Mapped[str | None] = mapped_column(String(30), nullable=True)


class AttendanceCorrection(Base):
    """ORM model for the attendance_corrections table."""

    __tablename__ = "attendance_corrections"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    attendance_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("attendance.id", name="fk_corrections_attendance"),
        nullable=False,
    )
    requested_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_corrections_requested"),
        nullable=False,
    )
    requested_check_in: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    requested_check_out: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_corrections_reviewed"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

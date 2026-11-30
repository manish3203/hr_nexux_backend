"""SQLAlchemy ORM models for recruitment (job openings, candidates, applications, interviews)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class JobOpening(Base):
    """ORM model for the job_openings table."""

    __tablename__ = "job_openings"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id", name="fk_job_openings_company"),
        nullable=False,
    )
    department_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("departments.id", name="fk_job_openings_department"),
        nullable=True,
    )
    designation_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("designations.id", name="fk_job_openings_designation"),
        nullable=True,
    )
    title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    vacancies: Mapped[int | None] = mapped_column(Integer, nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class Candidate(Base):
    """ORM model for the candidates table."""

    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    resume_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    experience_years: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), nullable=True
    )
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class JobApplication(Base):
    """ORM model for the job_applications table."""

    __tablename__ = "job_applications"
    __table_args__ = (
        UniqueConstraint(
            "job_opening_id", "candidate_id", name="uq_job_applications"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    job_opening_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("job_openings.id", name="fk_job_apps_opening"),
        nullable=False,
    )
    candidate_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("candidates.id", name="fk_job_apps_candidate"),
        nullable=False,
    )
    application_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Interview(Base):
    """ORM model for the interviews table."""

    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    application_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("job_applications.id", name="fk_interviews_application"),
        nullable=False,
    )
    interviewer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_interviews_interviewer"),
        nullable=False,
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    interview_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)

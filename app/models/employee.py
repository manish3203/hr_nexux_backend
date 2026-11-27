"""SQLAlchemy models for employees, addresses, and documents."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.auth import User
    from app.models.organization import Company, Department, Designation


class Employee(Base):
    """ORM model for the employees table."""

    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("company_id", "employee_code", name="uq_employees_company_code"),
        UniqueConstraint("company_id", "email", name="uq_employees_company_email"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id"),
        nullable=False,
    )
    employee_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)
    department_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("departments.id"),
        nullable=True,
    )
    designation_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("designations.id"),
        nullable=True,
    )
    reporting_manager_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("employees.id"),
        nullable=True,
    )
    employment_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    employment_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=True,
    )

    company: Mapped["Company"] = relationship(back_populates="employees")
    department: Mapped["Department | None"] = relationship(back_populates="employees")
    designation: Mapped["Designation | None"] = relationship(back_populates="employees")
    reporting_manager: Mapped["Employee | None"] = relationship(
        remote_side="Employee.id",
        back_populates="direct_reports",
    )
    direct_reports: Mapped[list["Employee"]] = relationship(
        back_populates="reporting_manager"
    )
    addresses: Mapped[list["EmployeeAddress"]] = relationship(back_populates="employee")
    documents: Mapped[list["EmployeeDocument"]] = relationship(back_populates="employee")
    user: Mapped["User | None"] = relationship(back_populates="employee")


class EmployeeAddress(Base):
    """ORM model for the employee_addresses table."""

    __tablename__ = "employee_addresses"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id"),
        nullable=False,
    )
    address_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(15), nullable=True)

    employee: Mapped["Employee"] = relationship(back_populates="addresses")


class EmployeeDocument(Base):
    """ORM model for the employee_documents table."""

    __tablename__ = "employee_documents"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id"),
        nullable=False,
    )
    document_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    document_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    file_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )

    employee: Mapped["Employee"] = relationship(back_populates="documents")

"""SQLAlchemy ORM models for payroll, salary structures, and payslips."""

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


class SalaryComponent(Base):
    """ORM model for the salary_components table."""

    __tablename__ = "salary_components"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    component_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    calculation_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool | None] = mapped_column(
        Boolean,
        default=True,
        server_default=text("TRUE"),
        nullable=True,
    )


class SalaryStructure(Base):
    """ORM model for the salary_structures table."""

    __tablename__ = "salary_structures"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id", name="fk_salary_structures_company"),
        nullable=False,
    )
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool | None] = mapped_column(
        Boolean,
        default=True,
        server_default=text("TRUE"),
        nullable=True,
    )


class SalaryStructureComponent(Base):
    """ORM model for the salary_structure_components table."""

    __tablename__ = "salary_structure_components"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    salary_structure_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("salary_structures.id", name="fk_ssc_structure"),
        nullable=False,
    )
    salary_component_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("salary_components.id", name="fk_ssc_component"),
        nullable=False,
    )
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    percentage: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), nullable=True)
    calculation_base: Mapped[str | None] = mapped_column(String(50), nullable=True)


class EmployeeSalaryAssignment(Base):
    """ORM model for the employee_salary_assignments table."""

    __tablename__ = "employee_salary_assignments"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_esa_employee"),
        nullable=False,
    )
    salary_structure_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("salary_structures.id", name="fk_esa_structure"),
        nullable=False,
    )
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    annual_ctc: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class PayrollRun(Base):
    """ORM model for the payroll_runs table."""

    __tablename__ = "payroll_runs"
    __table_args__ = (
        UniqueConstraint(
            "company_id", "payroll_month", "payroll_year", name="uq_payroll_runs"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    company_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("companies.id", name="fk_payroll_runs_company"),
        nullable=False,
    )
    payroll_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payroll_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Payslip(Base):
    """ORM model for the payslips table."""

    __tablename__ = "payslips"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    payroll_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("payroll_runs.id", name="fk_payslips_run"),
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("employees.id", name="fk_payslips_employee"),
        nullable=False,
    )
    gross_salary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    total_deductions: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )
    net_salary: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    payment_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=True,
    )


class PayslipItem(Base):
    """ORM model for the payslip_items table."""

    __tablename__ = "payslip_items"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    payslip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("payslips.id", name="fk_payslip_items_payslip"),
        nullable=False,
    )
    salary_component_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("salary_components.id", name="fk_payslip_items_component"),
        nullable=False,
    )
    component_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    component_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)

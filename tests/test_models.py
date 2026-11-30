"""Tests verifying all 30 HR Nexus database tables, columns, constraints, and FKs."""

from app.db.base import Base
import app.models  # noqa: F401
from app.models import Employee, User


def test_all_hrms_tables_registered() -> None:
    """Verify all 30 DBML tables across 8 modules are registered in SQLAlchemy metadata."""
    expected_tables = {
        # 1. Core / Organization
        "companies",
        "departments",
        "designations",
        # 2. Employees
        "employees",
        "employee_addresses",
        "employee_documents",
        # 3. Auth / Users / Roles
        "roles",
        "users",
        "user_roles",
        # 4. Attendance
        "attendance",
        "attendance_breaks",
        "attendance_corrections",
        # 5. Leave Management
        "leave_types",
        "leave_balances",
        "leave_requests",
        "leave_approvals",
        "holidays",
        # 6. Payroll
        "salary_components",
        "salary_structures",
        "salary_structure_components",
        "employee_salary_assignments",
        "payroll_runs",
        "payslips",
        "payslip_items",
        # 7. Recruitment
        "job_openings",
        "candidates",
        "job_applications",
        "interviews",
        # 8. System
        "notifications",
        "audit_logs",
    }
    assert set(Base.metadata.tables.keys()) == expected_tables


def test_employees_and_users_extended_columns() -> None:
    """Verify employees has full DBML columns and users keeps auth security columns."""
    employees = Employee.__table__
    assert list(employees.columns.keys()) == [
        "id",
        "company_id",
        "employee_code",
        "first_name",
        "last_name",
        "email",
        "phone",
        "gender",
        "date_of_birth",
        "joining_date",
        "department_id",
        "designation_id",
        "reporting_manager_id",
        "employment_type",
        "employment_status",
        "created_at",
        "updated_at",
    ]
    assert {fk.target_fullname for fk in employees.foreign_keys} == {
        "companies.id",
        "departments.id",
        "designations.id",
        "employees.id",
    }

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

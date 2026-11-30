"""Add remaining HRMS module tables and employee profile columns.

Revision ID: 0003_add_remaining_hrms_tables
Revises: 0002_seed_roles
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_remaining_hrms_tables"
down_revision: Union[str, Sequence[str], None] = "0002_seed_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK_BIGINT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    """Create remaining HRMS tables and extend employees with organization/profile columns."""
    # 1. Organization
    op.create_table(
        "departments",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_departments_company"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_id", "name", name="uq_departments_company_name"),
    )

    op.create_table(
        "designations",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("level", sa.String(length=50), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_designations_company"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 2. Employees (extend existing employees table + add child tables)
    with op.batch_alter_table("employees") as batch_op:
        batch_op.add_column(sa.Column("gender", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("date_of_birth", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("department_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("designation_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("reporting_manager_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("employment_type", sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column("employment_status", sa.String(length=30), nullable=True))
        batch_op.create_foreign_key(
            "fk_employees_department", "departments", ["department_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_employees_designation", "designations", ["designation_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_employees_manager", "employees", ["reporting_manager_id"], ["id"]
        )

    op.create_table(
        "employee_addresses",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("address_type", sa.String(length=30), nullable=True),
        sa.Column("address_line1", sa.String(length=255), nullable=True),
        sa.Column("address_line2", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("postal_code", sa.String(length=15), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_emp_addresses_employee"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "employee_documents",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("document_type", sa.String(length=50), nullable=True),
        sa.Column("document_name", sa.String(length=150), nullable=True),
        sa.Column("file_url", sa.Text(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_emp_documents_employee"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 4. Attendance
    op.create_table(
        "attendance",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("check_in", sa.DateTime(), nullable=True),
        sa.Column("check_out", sa.DateTime(), nullable=True),
        sa.Column("total_work_minutes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_attendance_employee"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_emp_date"),
    )

    op.create_table(
        "attendance_breaks",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("attendance_id", sa.BigInteger(), nullable=False),
        sa.Column("break_start", sa.DateTime(), nullable=True),
        sa.Column("break_end", sa.DateTime(), nullable=True),
        sa.Column("break_type", sa.String(length=30), nullable=True),
        sa.ForeignKeyConstraint(["attendance_id"], ["attendance.id"], name="fk_breaks_attendance"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "attendance_corrections",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("attendance_id", sa.BigInteger(), nullable=False),
        sa.Column("requested_by", sa.BigInteger(), nullable=False),
        sa.Column("requested_check_in", sa.DateTime(), nullable=True),
        sa.Column("requested_check_out", sa.DateTime(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["attendance_id"], ["attendance.id"], name="fk_corrections_attendance"),
        sa.ForeignKeyConstraint(["requested_by"], ["employees.id"], name="fk_corrections_requested"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["employees.id"], name="fk_corrections_reviewed"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 5. Leave Management
    op.create_table(
        "leave_types",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_paid", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_leave_types_company"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "leave_balances",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("leave_type_id", sa.BigInteger(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("allocated_days", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("used_days", sa.Numeric(precision=6, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("carried_forward_days", sa.Numeric(precision=6, scale=2), server_default=sa.text("0"), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_leave_balances_employee"),
        sa.ForeignKeyConstraint(["leave_type_id"], ["leave_types.id"], name="fk_leave_balances_type"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balances"),
    )

    op.create_table(
        "leave_requests",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("leave_type_id", sa.BigInteger(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("total_days", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_leave_requests_employee"),
        sa.ForeignKeyConstraint(["leave_type_id"], ["leave_types.id"], name="fk_leave_requests_type"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "leave_approvals",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("leave_request_id", sa.BigInteger(), nullable=False),
        sa.Column("approver_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=True),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("action_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["leave_request_id"], ["leave_requests.id"], name="fk_leave_approvals_request"),
        sa.ForeignKeyConstraint(["approver_id"], ["employees.id"], name="fk_leave_approvals_approver"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "holidays",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=True),
        sa.Column("holiday_date", sa.Date(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_holidays_company"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 6. Payroll
    op.create_table(
        "salary_components",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=True),
        sa.Column("component_type", sa.String(length=30), nullable=True),
        sa.Column("calculation_type", sa.String(length=30), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "salary_structures",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_salary_structures_company"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "salary_structure_components",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("salary_structure_id", sa.BigInteger(), nullable=False),
        sa.Column("salary_component_id", sa.BigInteger(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("percentage", sa.Numeric(precision=7, scale=2), nullable=True),
        sa.Column("calculation_base", sa.String(length=50), nullable=True),
        sa.ForeignKeyConstraint(["salary_structure_id"], ["salary_structures.id"], name="fk_ssc_structure"),
        sa.ForeignKeyConstraint(["salary_component_id"], ["salary_components.id"], name="fk_ssc_component"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "employee_salary_assignments",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("salary_structure_id", sa.BigInteger(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("annual_ctc", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_esa_employee"),
        sa.ForeignKeyConstraint(["salary_structure_id"], ["salary_structures.id"], name="fk_esa_structure"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "payroll_runs",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("payroll_month", sa.Integer(), nullable=True),
        sa.Column("payroll_year", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_payroll_runs_company"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_id", "payroll_month", "payroll_year", name="uq_payroll_runs"),
    )

    op.create_table(
        "payslips",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("payroll_run_id", sa.BigInteger(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("gross_salary", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("total_deductions", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("net_salary", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("payment_status", sa.String(length=30), nullable=True),
        sa.Column("generated_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["payroll_run_id"], ["payroll_runs.id"], name="fk_payslips_run"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_payslips_employee"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "payslip_items",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("payslip_id", sa.BigInteger(), nullable=False),
        sa.Column("salary_component_id", sa.BigInteger(), nullable=False),
        sa.Column("component_name", sa.String(length=100), nullable=True),
        sa.Column("component_type", sa.String(length=30), nullable=True),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.ForeignKeyConstraint(["payslip_id"], ["payslips.id"], name="fk_payslip_items_payslip"),
        sa.ForeignKeyConstraint(["salary_component_id"], ["salary_components.id"], name="fk_payslip_items_component"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 7. Recruitment
    op.create_table(
        "job_openings",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("department_id", sa.BigInteger(), nullable=True),
        sa.Column("designation_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=150), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("vacancies", sa.Integer(), nullable=True),
        sa.Column("employment_type", sa.String(length=30), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_job_openings_company"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], name="fk_job_openings_department"),
        sa.ForeignKeyConstraint(["designation_id"], ["designations.id"], name="fk_job_openings_designation"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "candidates",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=True),
        sa.Column("last_name", sa.String(length=100), nullable=True),
        sa.Column("email", sa.String(length=150), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("resume_url", sa.Text(), nullable=True),
        sa.Column("experience_years", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "job_applications",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("job_opening_id", sa.BigInteger(), nullable=False),
        sa.Column("candidate_id", sa.BigInteger(), nullable=False),
        sa.Column("application_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["job_opening_id"], ["job_openings.id"], name="fk_job_apps_opening"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], name="fk_job_apps_candidate"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_opening_id", "candidate_id", name="uq_job_applications"),
    )

    op.create_table(
        "interviews",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("application_id", sa.BigInteger(), nullable=False),
        sa.Column("interviewer_id", sa.BigInteger(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("interview_type", sa.String(length=30), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["application_id"], ["job_applications.id"], name="fk_interviews_application"),
        sa.ForeignKeyConstraint(["interviewer_id"], ["employees.id"], name="fk_interviews_interviewer"),
        sa.PrimaryKeyConstraint("id"),
    )

    # 8. System
    op.create_table(
        "notifications",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("notification_type", sa.String(length=50), nullable=True),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("FALSE"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_notifications_user"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=True),
        sa.Column("table_name", sa.String(length=100), nullable=True),
        sa.Column("record_id", sa.BigInteger(), nullable=True),
        sa.Column("old_values", sa.JSON(), nullable=True),
        sa.Column("new_values", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_audit_logs_user"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Drop remaining HRMS tables and revert added employees columns."""
    op.drop_table("audit_logs")
    op.drop_table("notifications")
    op.drop_table("interviews")
    op.drop_table("job_applications")
    op.drop_table("candidates")
    op.drop_table("job_openings")
    op.drop_table("payslip_items")
    op.drop_table("payslips")
    op.drop_table("payroll_runs")
    op.drop_table("employee_salary_assignments")
    op.drop_table("salary_structure_components")
    op.drop_table("salary_structures")
    op.drop_table("salary_components")
    op.drop_table("holidays")
    op.drop_table("leave_approvals")
    op.drop_table("leave_requests")
    op.drop_table("leave_balances")
    op.drop_table("leave_types")
    op.drop_table("attendance_corrections")
    op.drop_table("attendance_breaks")
    op.drop_table("attendance")
    op.drop_table("employee_documents")
    op.drop_table("employee_addresses")

    with op.batch_alter_table("employees") as batch_op:
        batch_op.drop_constraint("fk_employees_manager", type_="foreignkey")
        batch_op.drop_constraint("fk_employees_designation", type_="foreignkey")
        batch_op.drop_constraint("fk_employees_department", type_="foreignkey")
        batch_op.drop_column("employment_status")
        batch_op.drop_column("employment_type")
        batch_op.drop_column("reporting_manager_id")
        batch_op.drop_column("designation_id")
        batch_op.drop_column("department_id")
        batch_op.drop_column("date_of_birth")
        batch_op.drop_column("gender")

    op.drop_table("designations")
    op.drop_table("departments")

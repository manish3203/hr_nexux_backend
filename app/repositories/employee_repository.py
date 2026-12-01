"""SQLAlchemy repository for employees."""

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.employee import Employee


class EmployeeRepository:
    """Parameterized SQLAlchemy data-access operations for employees."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, employee_id: int) -> Employee | None:
        """Fetch an employee by primary key (for resolving authenticated tenant context)."""
        return self._session.scalar(select(Employee).where(Employee.id == employee_id))

    def get_by_id_and_company(self, employee_id: int, company_id: int) -> Employee | None:
        """Fetch an employee scoped strictly by company_id."""
        return self._session.scalar(
            select(Employee).where(
                Employee.id == employee_id,
                Employee.company_id == company_id,
            )
        )

    def get_by_company_and_email(self, company_id: int, email: str) -> Employee | None:
        """Fetch an employee by (company_id, email)."""
        return self._session.scalar(
            select(Employee).where(
                Employee.company_id == company_id,
                Employee.email == email,
            )
        )

    def get_by_company_and_code(
        self, company_id: int, employee_code: str
    ) -> Employee | None:
        """Fetch an employee by (company_id, employee_code)."""
        return self._session.scalar(
            select(Employee).where(
                Employee.company_id == company_id,
                Employee.employee_code == employee_code,
            )
        )

    def list_by_department_and_company(
        self, department_id: int, company_id: int
    ) -> list[Employee]:
        """List all employees assigned to a department within a company."""
        return list(
            self._session.scalars(
                select(Employee)
                .where(
                    Employee.company_id == company_id,
                    Employee.department_id == department_id,
                )
                .order_by(Employee.id)
            ).all()
        )

    def _count_active_by_column(
        self, column, target_id: int, company_id: int
    ) -> int:
        """Count active employees matching a given foreign-key column within a company."""
        inactive_statuses = ("INACTIVE", "TERMINATED", "RESIGNED")
        stmt = (
            select(func.count(Employee.id))
            .outerjoin(User, User.employee_id == Employee.id)
            .where(
                Employee.company_id == company_id,
                column == target_id,
                or_(
                    Employee.employment_status.is_(None),
                    func.upper(Employee.employment_status).notin_(inactive_statuses),
                ),
                or_(User.id.is_(None), User.is_active.is_(True)),
            )
        )
        return int(self._session.scalar(stmt) or 0)

    def count_active_by_department(
        self, department_id: int, company_id: int
    ) -> int:
        """Count active employees currently assigned to a department."""
        return self._count_active_by_column(
            Employee.department_id, department_id, company_id
        )

    def count_active_by_designation(
        self, designation_id: int, company_id: int
    ) -> int:
        """Count active employees currently assigned to a designation."""
        return self._count_active_by_column(
            Employee.designation_id, designation_id, company_id
        )

    def create(
        self,
        *,
        company_id: int,
        first_name: str,
        last_name: str,
        email: str,
        joining_date: date,
        phone: str | None = None,
        employee_code: str | None = None,
    ) -> Employee:
        """Persist a new employee and flush to populate its generated id."""
        employee = Employee(
            company_id=company_id,
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            joining_date=joining_date,
        )
        self._session.add(employee)
        self._session.flush()
        return employee

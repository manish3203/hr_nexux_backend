"""SQLAlchemy repository for employees."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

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

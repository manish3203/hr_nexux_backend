"""Domain models package (all 8 HRMS modules)."""

from app.models.attendance import Attendance, AttendanceBreak, AttendanceCorrection
from app.models.auth import Role, User, UserRole
from app.models.company import Company
from app.models.employee import Employee, EmployeeAddress, EmployeeDocument
from app.models.leave import (
    Holiday,
    LeaveApproval,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
)
from app.models.organization import Department, Designation
from app.models.payroll import (
    EmployeeSalaryAssignment,
    PayrollRun,
    Payslip,
    PayslipItem,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureComponent,
)
from app.models.recruitment import (
    Candidate,
    Interview,
    JobApplication,
    JobOpening,
)
from app.models.system import AuditLog, Notification

__all__ = [
    "Attendance",
    "AttendanceBreak",
    "AttendanceCorrection",
    "AuditLog",
    "Candidate",
    "Company",
    "Department",
    "Designation",
    "Employee",
    "EmployeeAddress",
    "EmployeeDocument",
    "EmployeeSalaryAssignment",
    "Holiday",
    "Interview",
    "JobApplication",
    "JobOpening",
    "LeaveApproval",
    "LeaveBalance",
    "LeaveRequest",
    "LeaveType",
    "Notification",
    "PayrollRun",
    "Payslip",
    "PayslipItem",
    "Role",
    "SalaryComponent",
    "SalaryStructure",
    "SalaryStructureComponent",
    "User",
    "UserRole",
]

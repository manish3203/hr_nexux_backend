"""Domain error definitions shared across service and API layers."""


class DomainError(Exception):
    """Base class for all business/domain errors mapped to uniform HTTP error responses."""

    code: str = "DOMAIN_ERROR"
    message: str = "A domain error occurred"
    status_code: int = 400

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        if code is not None:
            self.code = code
        if message is not None:
            self.message = message
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)


class InvalidCredentialsError(DomainError):
    """Raised when login email or password is invalid."""

    code = "INVALID_CREDENTIALS"
    message = "Invalid email or password"
    status_code = 401


class InactiveAccountError(DomainError):
    """Raised when an inactive user attempts to log in or access protected routes."""

    code = "ACCOUNT_INACTIVE"
    message = "User account is inactive"
    status_code = 403


class AccountLockedError(DomainError):
    """Raised when a user account is locked due to repeated failed login attempts."""

    code = "ACCOUNT_LOCKED"
    message = "Account is temporarily locked due to multiple failed login attempts"
    status_code = 423


class PasswordChangeRequiredError(DomainError):
    """Raised when a restricted token is used on an endpoint other than change-password."""

    code = "PASSWORD_CHANGE_REQUIRED"
    message = "Password change is required before accessing this resource"
    status_code = 403


class InvalidTokenError(DomainError):
    """Raised when a bearer token is missing, malformed, or expired."""

    code = "INVALID_TOKEN"
    message = "Invalid or expired authentication token"
    status_code = 401


class InsufficientPermissionsError(DomainError):
    """Raised when an authenticated user lacks any required role."""

    code = "FORBIDDEN"
    message = "You do not have permission to perform this action"
    status_code = 403


class DuplicateEmailError(DomainError):
    """Raised when a company, employee, or user email already exists."""

    code = "DUPLICATE_EMAIL"
    message = "Email address is already in use"
    status_code = 409


class DuplicateUsernameError(DomainError):
    """Raised when a username is already taken."""

    code = "DUPLICATE_USERNAME"
    message = "Username is already in use"
    status_code = 409


class DuplicateEmployeeCodeError(DomainError):
    """Raised when an employee code already exists within the company."""

    code = "DUPLICATE_EMPLOYEE_CODE"
    message = "Employee code is already in use for this company"
    status_code = 409


class WeakPasswordError(DomainError):
    """Raised when a password fails the complexity policy."""

    code = "WEAK_PASSWORD"
    message = "Password must be at least 8 characters long and contain letters and numbers"
    status_code = 400


class SamePasswordError(DomainError):
    """Raised when the new password matches the current password."""

    code = "SAME_PASSWORD"
    message = "New password must be different from the current password"
    status_code = 400


class InvalidOldPasswordError(DomainError):
    """Raised when the provided current password does not match."""

    code = "INVALID_OLD_PASSWORD"
    message = "Current password is incorrect"
    status_code = 400


class ResourceNotFoundError(DomainError):
    """Raised when a requested entity does not exist or is outside tenant scope."""

    code = "NOT_FOUND"
    message = "Requested resource was not found"
    status_code = 404


class ForbiddenRoleChangeError(DomainError):
    """Raised when a role assignment/removal violates business rules."""

    code = "FORBIDDEN_ROLE_CHANGE"
    message = "Requested role change is not permitted"
    status_code = 400


class ForbiddenUserActionError(DomainError):
    """Raised when a user status/account action violates business safety rules."""

    code = "FORBIDDEN_USER_ACTION"
    message = "Requested user action is not permitted"
    status_code = 400


class DuplicateDepartmentError(DomainError):
    """Raised when a department name already exists within the company."""

    code = "DUPLICATE_DEPARTMENT"
    message = "Department with this name already exists in the company"
    status_code = 409


class DepartmentHasEmployeesError(DomainError):
    """Raised when attempting to delete a department that still has active employees."""

    code = "DEPARTMENT_HAS_EMPLOYEES"
    message = "Cannot delete department while active employees are assigned"
    status_code = 400


class DuplicateDesignationError(DomainError):
    """Raised when a designation title already exists within the company."""

    code = "DUPLICATE_DESIGNATION"
    message = "Designation with this title already exists in the company"
    status_code = 409


class DesignationInUseError(DomainError):
    """Raised when attempting to delete a designation still assigned to active employees."""

    code = "DESIGNATION_IN_USE"
    message = "Cannot delete designation while active employees are assigned"
    status_code = 400


class RoleAlreadyAssignedError(DomainError):
    """Raised when attempting to assign a role the user already holds."""

    code = "ROLE_ALREADY_ASSIGNED"
    message = "User already has the specified role"
    status_code = 409

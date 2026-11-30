"""User provisioning, status lifecycle, password reset, RBAC, and profile service."""

from dataclasses import dataclass
from datetime import date

from app.core.config import Settings
from app.core.errors import (
    DuplicateEmailError,
    DuplicateEmployeeCodeError,
    ForbiddenRoleChangeError,
    ForbiddenUserActionError,
    InsufficientPermissionsError,
    ResourceNotFoundError,
    RoleAlreadyAssignedError,
)
from app.core.guards import ROLE_ADMIN, ROLE_EMPLOYEE
from app.core.logging import get_logger
from app.core.security import generate_temporary_password, hash_password
from app.models.auth import Role, User
from app.models.employee import Employee
from app.repositories.interfaces import UnitOfWorkProtocol
from app.services.auth_service import UserDTO

logger = get_logger("services.users")


@dataclass(frozen=True, slots=True)
class CreateUserCommand:
    """Service input for creating a company employee and user account."""

    first_name: str
    last_name: str
    email: str
    joining_date: date
    phone: str | None = None
    employee_code: str | None = None


@dataclass(frozen=True, slots=True)
class EmployeeDTO:
    """Safe employee output DTO."""

    id: int
    company_id: int
    employee_code: str | None
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    joining_date: date


@dataclass(frozen=True, slots=True)
class RoleDTO:
    """Safe role output DTO."""

    id: int
    name: str
    description: str | None


@dataclass(frozen=True, slots=True)
class CreatedUserResult:
    """Output DTO returned once on user creation including temporary password."""

    user: UserDTO
    employee: EmployeeDTO
    temporary_password: str


@dataclass(frozen=True, slots=True)
class UserListItemDTO:
    """Single user + employee entry returned by list_users."""

    user: UserDTO
    employee: EmployeeDTO


@dataclass(frozen=True, slots=True)
class UserListResult:
    """Paginated list of users within a company."""

    items: list[UserListItemDTO]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class ResetPasswordResult:
    """Output DTO returned once on password reset including temporary password."""

    user: UserDTO
    temporary_password: str


@dataclass(frozen=True, slots=True)
class UserRolesResult:
    """Output DTO after role assignment or removal."""

    user_id: int
    company_id: int
    roles: list[RoleDTO]


@dataclass(frozen=True, slots=True)
class MeResult:
    """Output DTO for GET /me."""

    user: UserDTO
    employee: EmployeeDTO
    company_id: int
    roles: list[RoleDTO]


def _to_user_dto(user: User, company_id: int, roles: list[Role]) -> UserDTO:
    return UserDTO(
        id=user.id,
        employee_id=user.employee_id,
        company_id=company_id,
        username=user.username,
        email=user.email,
        is_active=bool(user.is_active),
        must_change_password=bool(user.must_change_password),
        roles=[r.name for r in roles if r.name],
    )


def _to_employee_dto(employee: Employee) -> EmployeeDTO:
    return EmployeeDTO(
        id=employee.id,
        company_id=employee.company_id,
        employee_code=employee.employee_code,
        first_name=employee.first_name,
        last_name=employee.last_name,
        email=employee.email,
        phone=employee.phone,
        joining_date=employee.joining_date,
    )


def _to_role_dto(role: Role) -> RoleDTO:
    return RoleDTO(id=role.id, name=role.name or "", description=role.description)


class UserService:
    """Encapsulates tenant-isolated user management, RBAC, and profile lookup."""

    def __init__(self, uow: UnitOfWorkProtocol, settings: Settings) -> None:
        self._uow = uow
        self._settings = settings

    def create_user(self, *, company_id: int, cmd: CreateUserCommand) -> CreatedUserResult:
        """Create an employee and user in the caller's company with a random temp password."""
        company = self._uow.companies.get_by_id(company_id)
        if company is None:
            raise ResourceNotFoundError("Company not found")

        email = cmd.email.strip().lower()
        employee_code = cmd.employee_code.strip() if cmd.employee_code else None

        if self._uow.users.get_by_email(email) is not None:
            raise DuplicateEmailError("User email is already registered")
        if self._uow.employees.get_by_company_and_email(company_id, email) is not None:
            raise DuplicateEmailError("Employee email already exists in this company")
        if (
            employee_code is not None
            and self._uow.employees.get_by_company_and_code(company_id, employee_code)
            is not None
        ):
            raise DuplicateEmployeeCodeError()

        employee_role = self._uow.roles.get_by_name(ROLE_EMPLOYEE)
        if employee_role is None:
            raise ResourceNotFoundError("Required EMPLOYEE role is not seeded")

        temporary_password = generate_temporary_password(12)
        password_hash = hash_password(
            temporary_password, cost=self._settings.BCRYPT_COST
        )

        with self._uow:
            employee = self._uow.employees.create(
                company_id=company_id,
                employee_code=employee_code,
                first_name=cmd.first_name.strip(),
                last_name=cmd.last_name.strip(),
                email=email,
                phone=cmd.phone.strip() if cmd.phone else None,
                joining_date=cmd.joining_date,
            )
            user = self._uow.users.create(
                employee_id=employee.id,
                username=email,
                email=email,
                password_hash=password_hash,
                must_change_password=True,
            )
            self._uow.roles.assign_role(user.id, employee_role.id)

        logger.info(
            "Provisioned user_id=%s employee_id=%s company_id=%s",
            user.id,
            employee.id,
            company_id,
        )

        return CreatedUserResult(
            user=_to_user_dto(user, company_id, [employee_role]),
            employee=_to_employee_dto(employee),
            temporary_password=temporary_password,
        )

    def list_users(
        self,
        *,
        company_id: int,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> UserListResult:
        """List users in the caller's company with their employee profile and roles."""
        rows, total = self._uow.users.list_by_company(
            company_id,
            is_active=is_active,
            limit=limit,
            offset=offset,
        )
        user_ids = [user.id for user, _ in rows]
        roles_by_user = self._uow.roles.get_roles_for_users(user_ids)

        items = [
            UserListItemDTO(
                user=_to_user_dto(user, company_id, roles_by_user.get(user.id, [])),
                employee=_to_employee_dto(employee),
            )
            for user, employee in rows
        ]
        return UserListResult(items=items, total=total, limit=limit, offset=offset)

    def deactivate_user(
        self,
        *,
        company_id: int,
        actor_user_id: int,
        target_user_id: int,
    ) -> UserDTO:
        """Deactivate a user in the same company while protecting self and last active ADMIN."""
        user = self._uow.users.get_by_id_and_company(target_user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        if user.id == actor_user_id:
            raise ForbiddenUserActionError("You cannot deactivate your own account")

        roles = self._uow.roles.get_user_roles(user.id)
        role_names = {r.name for r in roles if r.name}
        if ROLE_ADMIN in role_names and user.is_active:
            active_admins = self._uow.roles.count_active_company_users_with_role(
                company_id, ROLE_ADMIN
            )
            if active_admins <= 1:
                raise ForbiddenUserActionError(
                    "Cannot deactivate the last active administrator of the company"
                )

        with self._uow:
            user.is_active = False
            self._uow.users.save(user)

        logger.info(
            "Deactivated user_id=%s by actor_user_id=%s company_id=%s",
            user.id,
            actor_user_id,
            company_id,
        )
        return _to_user_dto(user, company_id, roles)

    def activate_user(
        self,
        *,
        company_id: int,
        actor_user_id: int,
        target_user_id: int,
    ) -> UserDTO:
        """Activate a user in the same company and clear any stale login lock."""
        user = self._uow.users.get_by_id_and_company(target_user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        with self._uow:
            user.is_active = True
            user.failed_login_attempts = 0
            user.locked_until = None
            self._uow.users.save(user)

        roles = self._uow.roles.get_user_roles(user.id)
        logger.info(
            "Activated user_id=%s by actor_user_id=%s company_id=%s",
            user.id,
            actor_user_id,
            company_id,
        )
        return _to_user_dto(user, company_id, roles)

    def reset_password(
        self,
        *,
        company_id: int,
        actor_user_id: int,
        actor_roles: tuple[str, ...],
        target_user_id: int,
    ) -> ResetPasswordResult:
        """Generate a new 12-char temporary password and require change on next login."""
        user = self._uow.users.get_by_id_and_company(target_user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        roles = self._uow.roles.get_user_roles(user.id)
        target_role_names = {r.name for r in roles if r.name}
        if ROLE_ADMIN in target_role_names and ROLE_ADMIN not in actor_roles:
            raise InsufficientPermissionsError(
                "Only an administrator can reset an administrator's password"
            )

        temporary_password = generate_temporary_password(12)
        password_hash = hash_password(
            temporary_password, cost=self._settings.BCRYPT_COST
        )

        with self._uow:
            user.password_hash = password_hash
            user.must_change_password = True
            user.failed_login_attempts = 0
            user.locked_until = None
            self._uow.users.save(user)

        logger.info(
            "Reset password for user_id=%s by actor_user_id=%s company_id=%s",
            user.id,
            actor_user_id,
            company_id,
        )
        return ResetPasswordResult(
            user=_to_user_dto(user, company_id, roles),
            temporary_password=temporary_password,
        )

    def list_roles(self) -> list[RoleDTO]:
        """Return all available system roles."""
        return [_to_role_dto(role) for role in self._uow.roles.list_all()]

    def assign_role(
        self,
        *,
        company_id: int,
        target_user_id: int,
        role_name: str,
    ) -> UserRolesResult:
        """Assign a role to a user within the caller's company."""
        user = self._uow.users.get_by_id_and_company(target_user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        normalized_role = role_name.strip().upper()
        role = self._uow.roles.get_by_name(normalized_role)
        if role is None:
            raise ResourceNotFoundError("Role not found")

        if self._uow.roles.has_user_role(user.id, role.id):
            raise RoleAlreadyAssignedError()

        with self._uow:
            self._uow.roles.assign_role(user.id, role.id)

        updated_roles = self._uow.roles.get_user_roles(user.id)
        logger.info(
            "Assigned role=%s to user_id=%s company_id=%s",
            normalized_role,
            user.id,
            company_id,
        )
        return UserRolesResult(
            user_id=user.id,
            company_id=company_id,
            roles=[_to_role_dto(r) for r in updated_roles],
        )

    def remove_role(
        self,
        *,
        company_id: int,
        target_user_id: int,
        role_id: int,
    ) -> UserRolesResult:
        """Remove a role from a user while protecting EMPLOYEE and last ADMIN."""
        user = self._uow.users.get_by_id_and_company(target_user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        role = self._uow.roles.get_by_id(role_id)
        if role is None or not self._uow.roles.has_user_role(user.id, role.id):
            raise ResourceNotFoundError("Role assignment not found")

        if role.name == ROLE_EMPLOYEE:
            raise ForbiddenRoleChangeError("EMPLOYEE role cannot be removed")

        if role.name == ROLE_ADMIN:
            admin_count = self._uow.roles.count_company_users_with_role(
                company_id, ROLE_ADMIN
            )
            if admin_count <= 1:
                raise ForbiddenRoleChangeError(
                    "Cannot remove ADMIN role from the last administrator of the company"
                )

        with self._uow:
            self._uow.roles.remove_role(user.id, role.id)

        updated_roles = self._uow.roles.get_user_roles(user.id)
        logger.info(
            "Removed role_id=%s from user_id=%s company_id=%s",
            role_id,
            user.id,
            company_id,
        )
        return UserRolesResult(
            user_id=user.id,
            company_id=company_id,
            roles=[_to_role_dto(r) for r in updated_roles],
        )

    def get_me(self, *, company_id: int, user_id: int) -> MeResult:
        """Return authenticated user, employee, and role profile scoped by company_id."""
        user = self._uow.users.get_by_id_and_company(user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")

        employee = self._uow.employees.get_by_id_and_company(user.employee_id, company_id)
        if employee is None:
            raise ResourceNotFoundError("Employee not found")

        roles = self._uow.roles.get_user_roles(user.id)
        return MeResult(
            user=_to_user_dto(user, company_id, roles),
            employee=_to_employee_dto(employee),
            company_id=company_id,
            roles=[_to_role_dto(r) for r in roles],
        )

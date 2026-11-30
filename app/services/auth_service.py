"""Authentication business logic (registration, login, lockout, password change, token status)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.core.errors import (
    AccountLockedError,
    DuplicateEmailError,
    DuplicateUsernameError,
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidOldPasswordError,
    ResourceNotFoundError,
    SamePasswordError,
)
from app.core.guards import ROLE_ADMIN, ROLE_EMPLOYEE
from app.core.logging import get_logger
from app.core.security import (
    TOKEN_TYPE_ACCESS,
    TOKEN_TYPE_PASSWORD_CHANGE,
    create_access_token,
    create_password_change_token,
    hash_password,
    inspect_token,
    validate_password_policy,
    verify_password,
)
from app.repositories.interfaces import UnitOfWorkProtocol

logger = get_logger("services.auth")


@dataclass(frozen=True, slots=True)
class RegisterCompanyCommand:
    """Service input for registering a new company and initial admin."""

    company_name: str
    company_email: str
    first_name: str
    last_name: str
    email: str
    username: str
    password: str


@dataclass(frozen=True, slots=True)
class UserDTO:
    """Safe user output DTO."""

    id: int
    employee_id: int
    company_id: int
    username: str | None
    email: str | None
    is_active: bool
    must_change_password: bool
    roles: list[str]


@dataclass(frozen=True, slots=True)
class CompanyDTO:
    """Safe company output DTO."""

    id: int
    name: str
    email: str | None
    is_active: bool


@dataclass(frozen=True, slots=True)
class AuthSessionResult:
    """Output DTO for registration, login, and password change."""

    access_token: str
    token_scope: str
    expires_in: int
    expires_at: datetime
    must_change_password: bool
    user: UserDTO
    company: CompanyDTO | None = None


@dataclass(frozen=True, slots=True)
class TokenStatusResult:
    """Output DTO describing whether a bearer token is active, expired, or invalid."""

    valid: bool
    expired: bool
    reason: str | None
    token_scope: str | None
    must_change_password: bool | None
    user_id: int | None
    employee_id: int | None
    company_id: int | None
    roles: list[str]
    expires_at: datetime | None
    remaining_seconds: int


class AuthService:
    """Encapsulates authentication, lockout, registration, and token inspection rules."""

    def __init__(self, uow: UnitOfWorkProtocol, settings: Settings) -> None:
        self._uow = uow
        self._settings = settings

    def _build_token(
        self,
        *,
        user_id: int,
        employee_id: int,
        company_id: int,
        roles: list[str],
        restricted: bool,
    ) -> tuple[str, str, int, datetime]:
        if restricted:
            expires_minutes = self._settings.PASSWORD_CHANGE_TOKEN_EXPIRE_MINUTES
            token = create_password_change_token(
                user_id=user_id,
                employee_id=employee_id,
                company_id=company_id,
                roles=roles,
                secret_key=self._settings.JWT_SECRET_KEY,
                algorithm=self._settings.JWT_ALGORITHM,
                expires_minutes=expires_minutes,
            )
            token_scope = TOKEN_TYPE_PASSWORD_CHANGE
        else:
            expires_minutes = self._settings.ACCESS_TOKEN_EXPIRE_MINUTES
            token = create_access_token(
                user_id=user_id,
                employee_id=employee_id,
                company_id=company_id,
                roles=roles,
                secret_key=self._settings.JWT_SECRET_KEY,
                algorithm=self._settings.JWT_ALGORITHM,
                expires_minutes=expires_minutes,
            )
            token_scope = TOKEN_TYPE_ACCESS

        inspection = inspect_token(
            token,
            secret_key=self._settings.JWT_SECRET_KEY,
            algorithm=self._settings.JWT_ALGORITHM,
        )
        expires_at = inspection.expires_at or (
            datetime.now(UTC) + timedelta(minutes=expires_minutes)
        )
        return token, token_scope, expires_minutes * 60, expires_at

    def register_company(self, cmd: RegisterCompanyCommand) -> AuthSessionResult:
        """Create company, initial employee, admin user, and roles atomically."""
        company_email = cmd.company_email.strip().lower()
        user_email = cmd.email.strip().lower()
        username = cmd.username.strip()

        validate_password_policy(cmd.password)

        if self._uow.companies.get_by_email(company_email) is not None:
            raise DuplicateEmailError("Company email is already registered")
        if self._uow.users.get_by_email(user_email) is not None:
            raise DuplicateEmailError("User email is already registered")
        if self._uow.users.get_by_username(username) is not None:
            raise DuplicateUsernameError("Username is already taken")

        admin_role = self._uow.roles.get_by_name(ROLE_ADMIN)
        employee_role = self._uow.roles.get_by_name(ROLE_EMPLOYEE)
        if admin_role is None or employee_role is None:
            raise ResourceNotFoundError("Required system roles are not seeded")

        password_hash = hash_password(cmd.password, cost=self._settings.BCRYPT_COST)
        today = datetime.now(UTC).date()

        with self._uow:
            company = self._uow.companies.create(
                name=cmd.company_name.strip(),
                email=company_email,
            )
            employee = self._uow.employees.create(
                company_id=company.id,
                first_name=cmd.first_name.strip(),
                last_name=cmd.last_name.strip(),
                email=user_email,
                joining_date=today,
            )
            user = self._uow.users.create(
                employee_id=employee.id,
                username=username,
                email=user_email,
                password_hash=password_hash,
                must_change_password=False,
            )
            self._uow.roles.assign_role(user.id, admin_role.id)
            self._uow.roles.assign_role(user.id, employee_role.id)

        roles = [ROLE_ADMIN, ROLE_EMPLOYEE]
        token, token_scope, expires_in, expires_at = self._build_token(
            user_id=user.id,
            employee_id=employee.id,
            company_id=company.id,
            roles=roles,
            restricted=False,
        )
        logger.info("Registered company_id=%s admin user_id=%s", company.id, user.id)

        return AuthSessionResult(
            access_token=token,
            token_scope=token_scope,
            expires_in=expires_in,
            expires_at=expires_at,
            must_change_password=False,
            user=UserDTO(
                id=user.id,
                employee_id=employee.id,
                company_id=company.id,
                username=user.username,
                email=user.email,
                is_active=bool(user.is_active),
                must_change_password=False,
                roles=roles,
            ),
            company=CompanyDTO(
                id=company.id,
                name=company.name,
                email=company.email,
                is_active=bool(company.is_active),
            ),
        )

    def login(
        self,
        email: str,
        password: str,
        *,
        now: datetime | None = None,
    ) -> AuthSessionResult:
        """Authenticate a user, enforce lockout policy, and issue normal or restricted JWT."""
        normalized_email = email.strip().lower()
        current_time = now if now is not None else datetime.now(UTC).replace(tzinfo=None)

        user = self._uow.users.get_by_email(normalized_email)
        if user is None:
            raise InvalidCredentialsError()

        if not user.is_active:
            raise InactiveAccountError()

        if user.locked_until is not None:
            if user.locked_until > current_time:
                raise AccountLockedError()
            user.failed_login_attempts = 0
            user.locked_until = None

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            should_lock = (
                user.failed_login_attempts >= self._settings.MAX_FAILED_LOGIN_ATTEMPTS
            )
            if should_lock:
                user.locked_until = current_time + timedelta(
                    minutes=self._settings.LOCKOUT_DURATION_MINUTES
                )
            with self._uow:
                self._uow.users.save(user)

            logger.warning(
                "Failed login attempt user_id=%s attempts=%s locked=%s",
                user.id,
                user.failed_login_attempts,
                should_lock,
            )
            if should_lock:
                raise AccountLockedError()
            raise InvalidCredentialsError()

        with self._uow:
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login_at = current_time
            self._uow.users.save(user)

        employee = self._uow.employees.get_by_id(user.employee_id)
        if employee is None:
            raise ResourceNotFoundError("Employee record not found")

        roles = [r.name for r in self._uow.roles.get_user_roles(user.id) if r.name]
        token, token_scope, expires_in, expires_at = self._build_token(
            user_id=user.id,
            employee_id=employee.id,
            company_id=employee.company_id,
            roles=roles,
            restricted=bool(user.must_change_password),
        )

        logger.info(
            "User logged in user_id=%s company_id=%s must_change_password=%s",
            user.id,
            employee.company_id,
            user.must_change_password,
        )

        return AuthSessionResult(
            access_token=token,
            token_scope=token_scope,
            expires_in=expires_in,
            expires_at=expires_at,
            must_change_password=bool(user.must_change_password),
            user=UserDTO(
                id=user.id,
                employee_id=employee.id,
                company_id=employee.company_id,
                username=user.username,
                email=user.email,
                is_active=bool(user.is_active),
                must_change_password=bool(user.must_change_password),
                roles=roles,
            ),
        )

    def change_password(
        self,
        *,
        user_id: int,
        company_id: int,
        old_password: str,
        new_password: str,
    ) -> AuthSessionResult:
        """Verify old password, apply new password, clear must_change_password, and issue access token."""
        user = self._uow.users.get_by_id_and_company(user_id, company_id)
        if user is None:
            raise ResourceNotFoundError("User not found")
        if not user.is_active:
            raise InactiveAccountError()

        if not verify_password(old_password, user.password_hash):
            raise InvalidOldPasswordError()

        if new_password == old_password:
            raise SamePasswordError()

        validate_password_policy(new_password)

        new_hash = hash_password(new_password, cost=self._settings.BCRYPT_COST)
        with self._uow:
            user.password_hash = new_hash
            user.must_change_password = False
            user.failed_login_attempts = 0
            user.locked_until = None
            self._uow.users.save(user)

        roles = [r.name for r in self._uow.roles.get_user_roles(user.id) if r.name]
        token, token_scope, expires_in, expires_at = self._build_token(
            user_id=user.id,
            employee_id=user.employee_id,
            company_id=company_id,
            roles=roles,
            restricted=False,
        )
        logger.info("Password changed user_id=%s company_id=%s", user.id, company_id)

        return AuthSessionResult(
            access_token=token,
            token_scope=token_scope,
            expires_in=expires_in,
            expires_at=expires_at,
            must_change_password=False,
            user=UserDTO(
                id=user.id,
                employee_id=user.employee_id,
                company_id=company_id,
                username=user.username,
                email=user.email,
                is_active=bool(user.is_active),
                must_change_password=False,
                roles=roles,
            ),
        )

    def check_token_status(
        self,
        token: str | None,
        *,
        now: datetime | None = None,
    ) -> TokenStatusResult:
        """Verify whether a bearer token is valid, expired, or belongs to an inactive user."""
        if not token:
            return TokenStatusResult(
                valid=False,
                expired=False,
                reason="MISSING_TOKEN",
                token_scope=None,
                must_change_password=None,
                user_id=None,
                employee_id=None,
                company_id=None,
                roles=[],
                expires_at=None,
                remaining_seconds=0,
            )

        inspection = inspect_token(
            token,
            secret_key=self._settings.JWT_SECRET_KEY,
            algorithm=self._settings.JWT_ALGORITHM,
        )
        if inspection.expired and inspection.payload is not None:
            return TokenStatusResult(
                valid=False,
                expired=True,
                reason="TOKEN_EXPIRED",
                token_scope=inspection.payload.token_type,
                must_change_password=None,
                user_id=inspection.payload.user_id,
                employee_id=inspection.payload.employee_id,
                company_id=inspection.payload.company_id,
                roles=list(inspection.payload.roles),
                expires_at=inspection.expires_at,
                remaining_seconds=0,
            )

        if not inspection.valid or inspection.payload is None:
            return TokenStatusResult(
                valid=False,
                expired=False,
                reason="INVALID_TOKEN",
                token_scope=None,
                must_change_password=None,
                user_id=None,
                employee_id=None,
                company_id=None,
                roles=[],
                expires_at=None,
                remaining_seconds=0,
            )

        payload = inspection.payload
        user = self._uow.users.get_by_id_and_company(
            payload.user_id, payload.company_id
        )
        if user is None:
            return TokenStatusResult(
                valid=False,
                expired=False,
                reason="INVALID_TOKEN",
                token_scope=None,
                must_change_password=None,
                user_id=None,
                employee_id=None,
                company_id=None,
                roles=[],
                expires_at=None,
                remaining_seconds=0,
            )

        if not user.is_active:
            return TokenStatusResult(
                valid=False,
                expired=False,
                reason="ACCOUNT_INACTIVE",
                token_scope=payload.token_type,
                must_change_password=bool(user.must_change_password),
                user_id=user.id,
                employee_id=user.employee_id,
                company_id=payload.company_id,
                roles=[],
                expires_at=inspection.expires_at,
                remaining_seconds=0,
            )

        current_utc = now if now is not None else datetime.now(UTC)
        if current_utc.tzinfo is None:
            current_utc = current_utc.replace(tzinfo=UTC)
        remaining = (
            max(0, int((inspection.expires_at - current_utc).total_seconds()))
            if inspection.expires_at is not None
            else 0
        )
        roles = [r.name for r in self._uow.roles.get_user_roles(user.id) if r.name]

        return TokenStatusResult(
            valid=True,
            expired=False,
            reason=None,
            token_scope=payload.token_type,
            must_change_password=bool(user.must_change_password),
            user_id=user.id,
            employee_id=user.employee_id,
            company_id=payload.company_id,
            roles=roles,
            expires_at=inspection.expires_at,
            remaining_seconds=remaining,
        )

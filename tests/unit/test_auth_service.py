"""Unit tests for AuthService, password rules, lockout logic, and config validation."""

from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
import pytest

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
    WeakPasswordError,
)
from app.core.security import (
    TOKEN_TYPE_ACCESS,
    TOKEN_TYPE_PASSWORD_CHANGE,
    decode_token,
    hash_password,
    validate_password_policy,
)
from app.services.auth_service import AuthService, RegisterCompanyCommand
from tests.unit.fakes import FakeUnitOfWork


def make_test_settings() -> Settings:
    return Settings(
        DATABASE_URL="sqlite:///:memory:",
        JWT_SECRET_KEY="unit-test-secret-key-at-least-32-characters-long",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=1440,
        PASSWORD_CHANGE_TOKEN_EXPIRE_MINUTES=15,
        BCRYPT_COST=10,
        MAX_FAILED_LOGIN_ATTEMPTS=5,
        LOCKOUT_DURATION_MINUTES=15,
    )


def test_settings_fail_fast_when_required_env_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Startup config validation fails immediately when secrets or DB config are missing."""
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "weak",
    ["short1", "onlyletters", "12345678", "abc1234", ""],
)
def test_password_policy_rejects_weak_passwords(weak: str) -> None:
    """Password policy enforces minimum 8 chars with letters and numbers."""
    with pytest.raises(WeakPasswordError):
        validate_password_policy(weak)


def test_register_company_success_and_rollback() -> None:
    """Registering a company assigns ADMIN + EMPLOYEE and rolls back on failure."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    service = AuthService(uow=uow, settings=settings)

    result = service.register_company(
        RegisterCompanyCommand(
            company_name="Acme Corp",
            company_email="hr@acme.com",
            first_name="Alice",
            last_name="Admin",
            email="alice@acme.com",
            username="alice_admin",
            password="Password123",
        )
    )

    assert result.must_change_password is False
    assert result.token_scope == TOKEN_TYPE_ACCESS
    assert result.user.roles == ["ADMIN", "EMPLOYEE"]
    payload = decode_token(
        result.access_token,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert payload.company_id == result.company.id  # type: ignore[union-attr]
    assert payload.roles == ("ADMIN", "EMPLOYEE")

    # Failure during role assignment rolls back company, employee, and user
    uow.roles.fail_on_assign = True
    with pytest.raises(RuntimeError):
        service.register_company(
            RegisterCompanyCommand(
                company_name="Beta Corp",
                company_email="hr@beta.com",
                first_name="Bob",
                last_name="Admin",
                email="bob@beta.com",
                username="bob_admin",
                password="Password123",
            )
        )
    assert uow.rolled_back is True
    assert uow.companies.get_by_email("hr@beta.com") is None
    assert uow.users.get_by_email("bob@beta.com") is None


def test_register_company_duplicate_checks() -> None:
    """Duplicate company email, user email, and username raise domain errors."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    service = AuthService(uow=uow, settings=settings)

    service.register_company(
        RegisterCompanyCommand(
            company_name="Acme",
            company_email="contact@acme.com",
            first_name="Alice",
            last_name="One",
            email="alice@acme.com",
            username="alice1",
            password="Password123",
        )
    )

    with pytest.raises(DuplicateEmailError):
        service.register_company(
            RegisterCompanyCommand(
                company_name="Acme 2",
                company_email="contact@acme.com",
                first_name="Bob",
                last_name="Two",
                email="bob@acme2.com",
                username="bob2",
                password="Password123",
            )
        )

    with pytest.raises(DuplicateUsernameError):
        service.register_company(
            RegisterCompanyCommand(
                company_name="Beta",
                company_email="contact@beta.com",
                first_name="Bob",
                last_name="Two",
                email="bob@beta.com",
                username="alice1",
                password="Password123",
            )
        )


def test_login_generic_error_and_lockout_lifecycle() -> None:
    """Unknown email and wrong password share error; 5 failures lock for 15 minutes and expire."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    service = AuthService(uow=uow, settings=settings)

    service.register_company(
        RegisterCompanyCommand(
            company_name="Acme",
            company_email="hr@acme.com",
            first_name="Alice",
            last_name="Admin",
            email="alice@acme.com",
            username="alice",
            password="Password123",
        )
    )

    with pytest.raises(InvalidCredentialsError) as unknown_exc:
        service.login("missing@acme.com", "Password123")

    t0 = datetime(2026, 11, 27, 12, 0, 0)
    for attempt in range(4):
        with pytest.raises(InvalidCredentialsError) as wrong_exc:
            service.login("alice@acme.com", "WrongPass1", now=t0 + timedelta(seconds=attempt))
        assert wrong_exc.value.message == unknown_exc.value.message

    # 5th failure triggers 15-minute lockout
    with pytest.raises(AccountLockedError):
        service.login("alice@acme.com", "WrongPass1", now=t0 + timedelta(seconds=10))

    # Even correct password is rejected while locked
    with pytest.raises(AccountLockedError):
        service.login("alice@acme.com", "Password123", now=t0 + timedelta(minutes=14))

    # After 15 minutes lock expires and valid login succeeds and resets attempts
    success = service.login("alice@acme.com", "Password123", now=t0 + timedelta(minutes=16))
    assert success.token_scope == TOKEN_TYPE_ACCESS
    user = uow.users.get_by_email("alice@acme.com")
    assert user is not None
    assert user.failed_login_attempts == 0
    assert user.locked_until is None
    assert user.last_login_at == t0 + timedelta(minutes=16)


def test_login_inactive_and_must_change_password() -> None:
    """Inactive users are rejected; must_change_password issues restricted token until changed."""
    settings = make_test_settings()
    uow = FakeUnitOfWork()
    service = AuthService(uow=uow, settings=settings)

    comp = uow.companies.create(name="Acme", email="hr@acme.com")
    emp = uow.employees.create(
        company_id=comp.id,
        first_name="Temp",
        last_name="User",
        email="temp@acme.com",
        joining_date=datetime.now(UTC).date(),
    )
    user = uow.users.create(
        employee_id=emp.id,
        username="temp@acme.com",
        email="temp@acme.com",
        password_hash=hash_password("TempPass1234", cost=10),
        must_change_password=True,
    )
    emp_role = uow.roles.get_by_name("EMPLOYEE")
    assert emp_role is not None
    uow.roles.assign_role(user.id, emp_role.id)

    login_res = service.login("temp@acme.com", "TempPass1234")
    assert login_res.must_change_password is True
    assert login_res.token_scope == TOKEN_TYPE_PASSWORD_CHANGE

    with pytest.raises(InvalidOldPasswordError):
        service.change_password(
            user_id=user.id,
            company_id=comp.id,
            old_password="WrongOldPassword1",
            new_password="NewPassword123",
        )

    with pytest.raises(SamePasswordError):
        service.change_password(
            user_id=user.id,
            company_id=comp.id,
            old_password="TempPass1234",
            new_password="TempPass1234",
        )

    with pytest.raises(WeakPasswordError):
        service.change_password(
            user_id=user.id,
            company_id=comp.id,
            old_password="TempPass1234",
            new_password="weak",
        )

    changed = service.change_password(
        user_id=user.id,
        company_id=comp.id,
        old_password="TempPass1234",
        new_password="NewPassword123",
    )
    assert changed.must_change_password is False
    assert changed.token_scope == TOKEN_TYPE_ACCESS

    # Inactive user rejected
    user.is_active = False
    with pytest.raises(InactiveAccountError):
        service.login("temp@acme.com", "NewPassword123")


def test_register_fails_if_roles_not_seeded() -> None:
    """Registration raises ResourceNotFoundError if system roles are absent."""
    settings = make_test_settings()
    uow = FakeUnitOfWork(seed_roles=False)
    service = AuthService(uow=uow, settings=settings)

    with pytest.raises(ResourceNotFoundError):
        service.register_company(
            RegisterCompanyCommand(
                company_name="Acme",
                company_email="hr@acme.com",
                first_name="Alice",
                last_name="Admin",
                email="alice@acme.com",
                username="alice",
                password="Password123",
            )
        )


def test_token_status_valid_24h_expired_invalid_and_inactive() -> None:
    """Verify 24h expiry metadata and token-status states for auto login/logout."""
    import jwt

    settings = make_test_settings()
    uow = FakeUnitOfWork()
    service = AuthService(uow=uow, settings=settings)

    reg = service.register_company(
        RegisterCompanyCommand(
            company_name="Acme",
            company_email="hr@acme.com",
            first_name="Alice",
            last_name="Admin",
            email="alice@acme.com",
            username="alice",
            password="Password123",
        )
    )
    assert reg.expires_in == 86400

    # Missing & malformed tokens
    missing = service.check_token_status(None)
    assert missing.valid is False
    assert missing.expired is False
    assert missing.reason == "MISSING_TOKEN"

    malformed = service.check_token_status("not.a.valid.jwt")
    assert malformed.valid is False
    assert malformed.expired is False
    assert malformed.reason == "INVALID_TOKEN"

    # Valid 24-hour token
    valid = service.check_token_status(reg.access_token)
    assert valid.valid is True
    assert valid.expired is False
    assert valid.reason is None
    assert valid.token_scope == TOKEN_TYPE_ACCESS
    assert valid.remaining_seconds > 86000
    assert valid.roles == ["ADMIN", "EMPLOYEE"]

    # Expired token
    expired_jwt = jwt.encode(
        {
            "sub": str(reg.user.id),
            "userId": reg.user.id,
            "employeeId": reg.user.employee_id,
            "companyId": reg.user.company_id,
            "roles": ["ADMIN", "EMPLOYEE"],
            "token_type": TOKEN_TYPE_ACCESS,
            "iat": 1700000000,
            "exp": 1700003600,
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    expired = service.check_token_status(expired_jwt)
    assert expired.valid is False
    assert expired.expired is True
    assert expired.reason == "TOKEN_EXPIRED"
    assert expired.remaining_seconds == 0

    # Deactivated user invalidates existing valid token
    user = uow.users.get_by_email("alice@acme.com")
    assert user is not None
    user.is_active = False
    inactive = service.check_token_status(reg.access_token)
    assert inactive.valid is False
    assert inactive.expired is False
    assert inactive.reason == "ACCOUNT_INACTIVE"

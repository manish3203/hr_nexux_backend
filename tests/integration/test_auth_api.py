"""Integration tests for /api/v1/auth/* endpoints."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_auth_service
from app.core.config import Settings
from app.models import Company, Employee, Role, User, UserRole
from app.services.auth_service import AuthService


def _assert_no_sensitive_fields(payload: object) -> None:
    serialized = str(payload)
    assert "password_hash" not in serialized
    assert "passwordHash" not in serialized
    assert "failed_login_attempts" not in serialized
    assert "failedLoginAttempts" not in serialized


def test_register_company_success_and_role_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Register company creates company, employee, user, ADMIN+EMPLOYEE roles, and forbids role field."""
    forbidden = client.post(
        "/api/v1/auth/register-company",
        json={
            "companyName": "Bad Co",
            "companyEmail": "bad@co.com",
            "firstName": "Eve",
            "lastName": "Hacker",
            "email": "eve@co.com",
            "username": "eve_bad",
            "password": "Password123",
            "role": "ADMIN",
        },
    )
    assert forbidden.status_code == 422
    assert forbidden.json()["success"] is False
    assert forbidden.json()["code"] == "VALIDATION_ERROR"

    resp = client.post(
        "/api/v1/auth/register-company",
        json={
            "companyName": "Acme Corp",
            "companyEmail": "hr@acme.com",
            "firstName": "Alice",
            "lastName": "Admin",
            "email": "alice@acme.com",
            "username": "alice_admin",
            "password": "Password123",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    _assert_no_sensitive_fields(data)
    assert data["mustChangePassword"] is False
    assert set(data["user"]["roles"]) == {"ADMIN", "EMPLOYEE"}
    assert "X-Request-ID" in resp.headers

    assert db_session.scalar(select(Company).where(Company.email == "hr@acme.com")) is not None
    assert db_session.scalar(select(User).where(User.email == "alice@acme.com")) is not None


def test_register_company_duplicates_and_rollback(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    test_settings: Settings,
) -> None:
    """Duplicate email/username fail cleanly, and mid-transaction error rolls back all inserts."""
    register_company_factory(
        company_email="dup@acme.com",
        email="first@acme.com",
        username="first_user",
    )

    dup_company = client.post(
        "/api/v1/auth/register-company",
        json={
            "companyName": "Dup Co",
            "companyEmail": "dup@acme.com",
            "firstName": "Bob",
            "lastName": "B",
            "email": "bob@dup.com",
            "username": "bob_dup",
            "password": "Password123",
        },
    )
    assert dup_company.status_code == 409
    assert dup_company.json() == {
        "success": False,
        "code": "DUPLICATE_EMAIL",
        "message": "Company email is already registered",
    }

    dup_username = client.post(
        "/api/v1/auth/register-company",
        json={
            "companyName": "Other Co",
            "companyEmail": "other@co.com",
            "firstName": "Bob",
            "lastName": "B",
            "email": "bob@other.com",
            "username": "first_user",
            "password": "Password123",
        },
    )
    assert dup_username.status_code == 409
    assert dup_username.json()["code"] == "DUPLICATE_USERNAME"

    # Simulate failure on role assignment inside register_company transaction
    from app.db.unit_of_work import SqlAlchemyUnitOfWork

    def _failing_auth_service() -> AuthService:
        uow = SqlAlchemyUnitOfWork(db_session)
        original_assign = uow.roles.assign_role

        def _boom(user_id: int, role_id: int):
            raise RuntimeError("Simulated DB failure")

        uow.roles.assign_role = _boom  # type: ignore[method-assign]
        _ = original_assign
        return AuthService(uow=uow, settings=test_settings)

    client.app.dependency_overrides[get_auth_service] = _failing_auth_service
    try:
        with TestClient(client.app, raise_server_exceptions=False) as err_client:
            failed = err_client.post(
                "/api/v1/auth/register-company",
                json={
                    "companyName": "Rollback Co",
                    "companyEmail": "rollback@co.com",
                    "firstName": "Roll",
                    "lastName": "Back",
                    "email": "roll@co.com",
                    "username": "rollback_user",
                    "password": "Password123",
                },
            )
    finally:
        client.app.dependency_overrides.pop(get_auth_service, None)

    assert failed.status_code == 500
    assert failed.json()["success"] is False
    assert (
        db_session.scalar(select(Company).where(Company.email == "rollback@co.com"))
        is None
    )
    assert (
        db_session.scalar(select(Employee).where(Employee.email == "roll@co.com"))
        is None
    )
    assert (
        db_session.scalar(select(User).where(User.email == "roll@co.com")) is None
    )


def test_login_generic_errors_inactive_lockout_and_expiry(
    client: TestClient,
    db_session: Session,
    register_company_factory,
) -> None:
    """Verify login success, generic error, inactive rejection, 5-failure lockout, and expiry."""
    register_company_factory(
        email="alice@acme.com",
        username="alice",
        password="Password123",
    )

    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@acme.com", "password": "Password123"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["code"] == "INVALID_CREDENTIALS"

    for _ in range(4):
        wrong = client.post(
            "/api/v1/auth/login",
            json={"email": "alice@acme.com", "password": "WrongPassword1"},
        )
        assert wrong.status_code == 401
        assert wrong.json() == unknown.json()

    # 5th failure locks the account
    fifth = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@acme.com", "password": "WrongPassword1"},
    )
    assert fifth.status_code == 423
    assert fifth.json()["code"] == "ACCOUNT_LOCKED"

    # Even valid password is blocked while locked
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@acme.com", "password": "Password123"},
    )
    assert locked.status_code == 423
    assert locked.json()["code"] == "ACCOUNT_LOCKED"

    # Simulate lock expiry in DB
    user = db_session.scalar(select(User).where(User.email == "alice@acme.com"))
    assert user is not None
    user.locked_until = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
    db_session.commit()

    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@acme.com", "password": "Password123"},
    )
    assert ok.status_code == 200
    _assert_no_sensitive_fields(ok.json())
    assert ok.json()["tokenScope"] == "access"

    db_session.refresh(user)
    assert user.failed_login_attempts == 0
    assert user.locked_until is None
    assert user.last_login_at is not None

    # Inactive user rejected
    user.is_active = False
    db_session.commit()
    inactive = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@acme.com", "password": "Password123"},
    )
    assert inactive.status_code == 403
    assert inactive.json()["code"] == "ACCOUNT_INACTIVE"


def test_must_change_password_flow_and_validation(
    client: TestClient,
    register_company_factory,
    create_user_factory,
) -> None:
    """Restricted token works only on /auth/change-password and issues normal token afterwards."""
    reg = register_company_factory(email="admin@acme.com", username="admin_acme")
    admin_token = reg["accessToken"]

    created = create_user_factory(admin_token, email="newbie@acme.com")
    temp_password = created["temporaryPassword"]

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "newbie@acme.com", "password": temp_password},
    )
    assert login_resp.status_code == 200
    restricted_token = login_resp.json()["accessToken"]
    assert login_resp.json()["mustChangePassword"] is True
    assert login_resp.json()["tokenScope"] == "password_change"

    # Blocked on /me and other endpoints with 403 PASSWORD_CHANGE_REQUIRED
    blocked_me = client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert blocked_me.status_code == 403
    assert blocked_me.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Wrong old password
    wrong_old = client.post(
        "/api/v1/auth/change-password",
        json={"oldPassword": "WrongOldPassword1", "newPassword": "NewPassword123"},
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert wrong_old.status_code == 400
    assert wrong_old.json()["code"] == "INVALID_OLD_PASSWORD"

    # Same as old password
    same_pw = client.post(
        "/api/v1/auth/change-password",
        json={"oldPassword": temp_password, "newPassword": temp_password},
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert same_pw.status_code == 400
    assert same_pw.json()["code"] == "SAME_PASSWORD"

    # Weak new password
    weak_pw = client.post(
        "/api/v1/auth/change-password",
        json={"oldPassword": temp_password, "newPassword": "short"},
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert weak_pw.status_code == 400
    assert weak_pw.json()["code"] == "WEAK_PASSWORD"

    # Valid change password issues normal token
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"oldPassword": temp_password, "newPassword": "BetterPassword123"},
        headers={"Authorization": f"Bearer {restricted_token}"},
    )
    assert changed.status_code == 200
    _assert_no_sensitive_fields(changed.json())
    assert changed.json()["mustChangePassword"] is False
    normal_token = changed.json()["accessToken"]

    me_resp = client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {normal_token}"},
    )
    assert me_resp.status_code == 200
    _assert_no_sensitive_fields(me_resp.json())
    assert me_resp.json()["user"]["email"] == "newbie@acme.com"


def test_token_status_endpoint_and_24h_expiry(
    client: TestClient,
    db_session: Session,
    register_company_factory,
    test_settings: Settings,
) -> None:
    """GET /auth/token-status reports valid 24h, expired, invalid, missing, and inactive states."""
    import jwt

    reg = register_company_factory(email="alice@acme.com", username="alice_status")
    assert reg["expiresIn"] == 86400
    token = reg["accessToken"]

    # Missing header
    missing = client.get("/api/v1/auth/token-status")
    assert missing.status_code == 200
    assert missing.json()["valid"] is False
    assert missing.json()["expired"] is False
    assert missing.json()["reason"] == "MISSING_TOKEN"

    # Malformed token
    invalid = client.get(
        "/api/v1/auth/token-status",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert invalid.status_code == 200
    assert invalid.json()["valid"] is False
    assert invalid.json()["reason"] == "INVALID_TOKEN"

    # Valid 24h token
    ok = client.get(
        "/api/v1/auth/token-status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok.status_code == 200
    ok_data = ok.json()
    assert ok_data["valid"] is True
    assert ok_data["expired"] is False
    assert ok_data["tokenScope"] == "access"
    assert ok_data["userId"] == reg["user"]["id"]
    assert ok_data["remainingSeconds"] > 86000

    # Expired token
    expired_jwt = jwt.encode(
        {
            "sub": str(reg["user"]["id"]),
            "userId": reg["user"]["id"],
            "employeeId": reg["user"]["employeeId"],
            "companyId": reg["company"]["id"],
            "roles": ["ADMIN", "EMPLOYEE"],
            "token_type": "access",
            "iat": 1700000000,
            "exp": 1700003600,
        },
        test_settings.JWT_SECRET_KEY,
        algorithm=test_settings.JWT_ALGORITHM,
    )
    expired = client.get(
        "/api/v1/auth/token-status",
        headers={"Authorization": f"Bearer {expired_jwt}"},
    )
    assert expired.status_code == 200
    assert expired.json()["valid"] is False
    assert expired.json()["expired"] is True
    assert expired.json()["reason"] == "TOKEN_EXPIRED"
    assert expired.json()["remainingSeconds"] == 0

    # Deactivated user invalidates session check
    user = db_session.scalar(select(User).where(User.email == "alice@acme.com"))
    assert user is not None
    user.is_active = False
    db_session.commit()

    deactivated = client.get(
        "/api/v1/auth/token-status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["valid"] is False
    assert deactivated.json()["reason"] == "ACCOUNT_INACTIVE"

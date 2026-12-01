"""Shared pytest fixtures and test factories for isolated integration tests."""

from collections.abc import Callable, Generator
from datetime import date
import os
from pathlib import Path
import shutil
import tempfile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import create_app


@pytest.fixture(scope="session")
def test_db_url() -> Generator[str, None, None]:
    """Provide an isolated test database URL, migrated cleanly via Alembic."""
    env_url = os.getenv("TEST_DATABASE_URL")
    temp_dir: str | None = None
    if env_url:
        url = env_url
    else:
        temp_dir = tempfile.mkdtemp(prefix="hr_nexus_test_")
        db_path = Path(temp_dir) / "test_hr_nexus.db"
        url = f"sqlite:///{db_path.as_posix()}"

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(alembic_cfg, "head")

    try:
        yield url
    finally:
        if temp_dir is not None:
            shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def test_engine(test_db_url: str):
    """Create SQLAlchemy engine bound to the isolated test database."""
    connect_args = {"check_same_thread": False} if test_db_url.startswith("sqlite") else {}
    engine = create_engine(test_db_url, connect_args=connect_args)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def test_settings(test_db_url: str) -> Settings:
    """Provide fast, deterministic settings for integration tests."""
    return Settings(
        DEBUG=False,
        DATABASE_URL=test_db_url,
        JWT_SECRET_KEY="integration-test-secret-key-at-least-32-chars",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=1440,
        PASSWORD_CHANGE_TOKEN_EXPIRE_MINUTES=15,
        BCRYPT_COST=10,
        MAX_FAILED_LOGIN_ATTEMPTS=5,
        LOCKOUT_DURATION_MINUTES=15,
    )


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    """Yield a clean database session and wipe mutable tables after each test."""
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with test_engine.begin() as conn:
            for table in (
                "user_roles",
                "users",
                "employees",
                "departments",
                "designations",
                "companies",
            ):
                conn.execute(text(f"DELETE FROM {table}"))


@pytest.fixture()
def client(
    db_session: Session,
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test DB and settings."""
    app = create_app(settings=test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = _override_get_settings

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def register_company_factory(client: TestClient) -> Callable[..., dict]:
    """Factory fixture to register a company + admin via POST /api/v1/auth/register-company."""
    counter = {"n": 0}

    def _register(
        *,
        company_name: str | None = None,
        company_email: str | None = None,
        first_name: str = "Alice",
        last_name: str = "Admin",
        email: str | None = None,
        username: str | None = None,
        password: str = "Password123",
    ) -> dict:
        counter["n"] += 1
        idx = counter["n"]
        payload = {
            "companyName": company_name or f"Company {idx}",
            "companyEmail": company_email or f"company{idx}@example.com",
            "firstName": first_name,
            "lastName": last_name,
            "email": email or f"admin{idx}@example.com",
            "username": username or f"admin_{idx}",
            "password": password,
        }
        resp = client.post("/api/v1/auth/register-company", json=payload)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _register


@pytest.fixture()
def create_user_factory(client: TestClient) -> Callable[..., dict]:
    """Factory fixture to provision a user under an admin/HR token."""
    counter = {"n": 0}

    def _create(
        token: str,
        *,
        first_name: str = "John",
        last_name: str = "Employee",
        email: str | None = None,
        phone: str = "555-0100",
        employee_code: str | None = None,
        joining_date: str | None = None,
    ) -> dict:
        counter["n"] += 1
        idx = counter["n"]
        payload = {
            "firstName": first_name,
            "lastName": last_name,
            "email": email or f"employee{idx}@example.com",
            "phone": phone,
            "employeeCode": employee_code or f"EMP-{idx:03d}",
            "joiningDate": joining_date or date(2026, 11, 1).isoformat(),
        }
        resp = client.post(
            "/api/v1/users",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _create


@pytest.fixture()
def make_token(test_settings: Settings) -> Callable[..., str]:
    """Factory fixture to build valid signed JWTs for arbitrary roles/tenants."""

    def _make(
        *,
        user_id: int,
        employee_id: int,
        company_id: int,
        roles: list[str],
    ) -> str:
        return create_access_token(
            user_id=user_id,
            employee_id=employee_id,
            company_id=company_id,
            roles=roles,
            secret_key=test_settings.JWT_SECRET_KEY,
            algorithm=test_settings.JWT_ALGORITHM,
            expires_minutes=test_settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        )

    return _make

# HR Nexus Backend — Learning Guide

This guide breaks down every backend engineering concept, pattern, and file used to build **hr-nexus-backend**. Use it as a study roadmap while reading the codebase.

---

## 1. Layered Architecture (Dependencies Point Inward)

Every feature in this project is split into **4 strict layers**, each with a single responsibility:

```text
API Layer (app/api/)           ── HTTP routes, status codes, Pydantic schemas
    │
    ▼
Service Layer (app/services/)  ── Business rules, validations, transaction boundaries
    │
    ▼
Repository Layer (app/repositories/) ── Parameterized SQL queries only
    │
    ▼
Core & Models (app/core/, app/models/) ── Config, security, errors, ORM tables
```

### Why this matters
- **API routes** (`app/api/v1/endpoints/*.py`) never write SQL queries or business logic—they only parse HTTP inputs, call an injected service, and return a response schema.
- **Services** (`app/services/*.py`) know **nothing about HTTP** (`Request`, `Response`, `status`, `HTTPException` never appear inside `app/services/`). That means you can reuse services in background jobs, CLI scripts, or unit tests without FastAPI.
- **Repositories** (`app/repositories/*.py`) contain **zero business rules**—only database reads/writes.

**Study files:**
- `app/api/v1/endpoints/departments.py` → `app/services/department_service.py` → `app/repositories/department_repository.py` → `app/models/organization.py`

---

## 2. Dependency Injection & Protocol Interfaces

Instead of creating database sessions or repositories inside endpoints/services, everything is **injected from the outside**:

- `app/repositories/interfaces.py` defines Python `Protocol` contracts (`CompanyRepositoryProtocol`, `DepartmentRepositoryProtocol`, `UserRepositoryProtocol`, `UnitOfWorkProtocol`).
- `app/api/dependencies.py` wires FastAPI `Depends(...)` providers (`get_db` → `get_uow` → `get_auth_service` / `get_user_service` / `get_company_service` / `get_department_service` / `get_designation_service`).

### Why this matters
In **unit tests** (`tests/unit/`), we pass `FakeUnitOfWork` (in-memory Python dicts) instead of PostgreSQL, so business-logic tests run in milliseconds with zero database setup.

**Study files:** `app/repositories/interfaces.py`, `app/api/dependencies.py`, `tests/unit/fakes.py`

---

## 3. Unit of Work & Atomic Transactions

Operations that touch multiple tables (for example, `POST /auth/register-company` creates a `Company` → `Employee` → `User` → `2 UserRole` rows) must succeed **all together or fail all together**.

- `app/db/unit_of_work.py` implements `SqlAlchemyUnitOfWork` as a context manager (`with self._uow:`).
- If the `with` block exits normally, `commit()` runs.
- If **any** exception is raised mid-way, `rollback()` runs automatically and nothing is left half-written in PostgreSQL.
- Database unique-constraint `IntegrityError`s are translated cleanly into domain errors (`_map_integrity_error`).

**Study files:** `app/db/unit_of_work.py`, `app/services/auth_service.py` (`register_company`)

---

## 4. Database Design, SQLAlchemy 2 ORM & Alembic Migrations

- **ORM Models (`app/models/`)**: Typed SQLAlchemy 2 `Mapped[...]` + `mapped_column(...)` definitions covering all 8 HRMS modules (`30` tables).
- **Versioned Migrations (`alembic/versions/`)**:
  - `0001_create_auth_tables.py` — Core auth tables (`companies`, `employees`, `roles`, `users`, `user_roles`).
  - `0002_seed_roles.py` — Idempotent role seeding (`ADMIN`, `HR`, `MANAGER`, `EMPLOYEE` via `ON CONFLICT DO NOTHING`).
  - `0003_add_remaining_hrms_tables.py` — Extends `employees` and creates the remaining `25` tables.
- **Cross-DB PK Trick**: `BigInteger().with_variant(Integer, "sqlite")` generates `BIGSERIAL` on PostgreSQL while still allowing Alembic migrations to run on SQLite in CI/local tests.

### Key lesson
Never edit tables manually in pgAdmin or use `create_all()` in production—always create a versioned Alembic migration so every environment stays identical.

**Study files:** `alembic/env.py`, `alembic/versions/*.py`, `app/models/*.py`

---

## 5. Environment Configuration & Fail-Fast Startup

- `app/core/config.py` uses `pydantic-settings` (`BaseSettings`) to load `.env` and validate every critical setting at startup:
  - `JWT_SECRET_KEY` (`min_length=32`, no insecure hardcoded fallback)
  - `ACCESS_TOKEN_EXPIRE_MINUTES` (`1440` = 24 hours)
  - `BCRYPT_COST` (`>= 10`)
  - `MAX_FAILED_LOGIN_ATTEMPTS` (`5`) & `LOCKOUT_DURATION_MINUTES` (`15`)
  - `@model_validator` verifies either `DATABASE_URL` or all `POSTGRES_*` fields exist.
- If a required variable is missing or invalid, the app **fails fast on boot** instead of crashing later in production.

**Study files:** `app/core/config.py`, `.env.example`

---

## 6. Authentication, Password Security & Account Lockout

1. **Password Hashing (`bcrypt`)**: Passwords are salted and hashed with `bcrypt.hashpw(..., bcrypt.gensalt(rounds=cost))`. Plaintext passwords and temporary passwords are never stored or logged.
2. **Password Policy**: Minimum 8 characters containing both letters and digits (`validate_password_policy`).
3. **Temporary Passwords**: `secrets.choice` + `secrets.SystemRandom().shuffle` generates cryptographically random 12-character temporary passwords returned **once** at creation/reset, with `must_change_password = True`.
4. **Account Lockout**:
   - Unknown email and wrong password return the exact same generic error (`401 INVALID_CREDENTIALS`) to prevent email enumeration.
   - 5 consecutive failed logins lock the account for 15 minutes (`423 ACCOUNT_LOCKED`).
   - Successful login (or lock expiry) resets `failed_login_attempts = 0` and records `last_login_at`.
5. **Dual JWT Scopes & Expiry**:
   - Normal **`access`** token (`24` hours / `1440` min) carries `{ userId, employeeId, companyId, roles, token_type: "access", iat, exp }`.
   - Restricted **`password_change`** token (`15` min) is issued when `must_change_password = True` and is accepted **only** by `POST /auth/change-password`. Every other endpoint rejects it with `403 PASSWORD_CHANGE_REQUIRED`.
   - `GET /auth/token-status` verifies signature + expiration + DB `is_active` state so clients can trigger automatic login/logout cleanly.

**Study files:** `app/core/security.py`, `app/services/auth_service.py`

---

## 7. Role-Based Access Control (RBAC) & Reusable Guards

- **Default Role Rule**: Every user automatically has `EMPLOYEE` (cannot be removed). Public signup (`POST /auth/register-company`) forbids a `role` field (`extra="forbid"`) and grants `ADMIN` + `EMPLOYEE`.
- **Reusable Guard (`require_roles`)**: Endpoints declare `Depends(require_roles("ADMIN", "HR"))` or `Depends(require_roles("ADMIN"))`. Adding a new role in the future requires zero changes to guard logic.
- **Safety Protections**:
  - Last `ADMIN` of a company cannot lose `ADMIN` (`400 FORBIDDEN_ROLE_CHANGE`) and cannot be deactivated (`400 FORBIDDEN_USER_ACTION`).
  - An `ADMIN` cannot deactivate themselves.
  - `HR` cannot reset an `ADMIN`'s password (prevents privilege escalation).

**Study files:** `app/core/guards.py`, `app/services/user_service.py`

---

## 8. Multi-Tenant Isolation (`company_id` from JWT)

- In a multi-company SaaS HRMS, **Company A must never read or modify Company B's data**.
- `company_id` is **always** read from `principal.company_id` inside the signed JWT—never trusted from the request body (`CreateUserRequest` ignores any `companyId` field).
- Every repository query filters by `company_id` (`get_by_id_and_company`, `list_by_company`), returning `404 NOT_FOUND` if an ID belongs to another company (preventing cross-tenant ID enumeration).

**Study files:** `app/repositories/user_repository.py`, `app/repositories/department_repository.py`, `app/repositories/designation_repository.py`

---

## 9. DTO Separation, Central Error Envelope & Structured Logging

- **Separate Schemas (`app/schemas/`)**: Database ORM objects are converted to safe Pydantic response models (`UserSummary`, `CompanyDetailsResponse`, etc.). Sensitive fields like `password_hash`, `failed_login_attempts`, and `locked_until` are **never** exposed.
- **Central Error Handling (`app/core/errors.py`, `app/main.py`)**: Services raise typed `DomainError` subclasses (`DuplicateEmailError`, `AccountLockedError`, `DepartmentHasEmployeesError`, etc.) and one central handler maps every error (including `422` validation and `500` errors) to one consistent JSON format:
  ```json
  { "success": false, "code": "ERROR_CODE", "message": "..." }
  ```
- **Structured Logging (`app/core/logging.py`)**: Middleware attaches a unique `X-Request-ID` to every request via `ContextVar` and emits JSON logs with `timestamp`, `level`, `request_id`, method, path, status, and duration—never logging credentials.

---

## 10. Soft Deletes & Referential Integrity

- Deleting `companies` is disabled (`405 Method Not Allowed`).
- `DELETE /departments/{id}` and `DELETE /designations/{id}` perform **soft deletes** (`is_active = False`) so historical employee/payroll records stay intact, and block deletion (`400 DEPARTMENT_HAS_EMPLOYEES` / `400 DESIGNATION_IN_USE`) if active employees are still assigned.

---

## 11. Testing Strategy (Unit + Integration)

1. **Unit Tests (`tests/unit/`)**: Fast tests using `FakeUnitOfWork` (no DB), testing password rules, lockout timing with injected `now`, rollback on errors, RBAC rules, soft-delete guards, and config fail-fast behavior.
2. **Integration Tests (`tests/integration/`)**: Real FastAPI `TestClient` wired to an isolated test database migrated via Alembic (`tests/conftest.py`), verifying HTTP status codes, JSON envelopes, JWT enforcement, DB constraints, and tenant isolation across all endpoints.

**Run all tests with coverage:**
```powershell
python -m pytest --cov=app.services --cov-report=term-missing -v
```

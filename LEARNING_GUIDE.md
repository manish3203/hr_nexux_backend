# HR Nexus Backend — Developer Code & Architecture Guide

This document explains **what happens inside the project**, **why each piece of code is written this way**, and **what problem each design choice prevents**—using your actual files in `hr-nexus-backend`.

---

## 1. End-to-End Request Lifecycle (What Actually Happens)

When a client sends `POST /api/v1/departments` with a Bearer token, here is the exact chain that runs:

```text
HTTP Request (POST /api/v1/departments)
  │
  ▼ 1. Middleware (app/main.py -> request_logging_middleware)
  │    Creates/reads X-Request-ID, starts timer, sets request_id_ctx
  │
  ▼ 2. FastAPI Body Validation (app/schemas/department.py -> CreateDepartmentRequest)
  │    Checks types & extra fields. Invalid? -> validation_error_handler -> 422 JSON
  │
  ▼ 3. Auth & Role Guard (app/core/guards.py -> require_roles("ADMIN", "HR"))
  │    Reads Bearer token -> decodes JWT -> checks token_type != "password_change"
  │    Checks if "ADMIN" or "HR" is in principal.roles -> else 403 FORBIDDEN
  │
  ▼ 4. Dependency Injection (app/api/dependencies.py)
  │    get_db() opens SQLAlchemy Session -> get_uow() wraps it -> get_department_service()
  │
  ▼ 5. Endpoint Handler (app/api/v1/endpoints/departments.py -> create_department)
  │    Extracts company_id from principal (JWT), passes inputs to DepartmentService
  │
  ▼ 6. Service Layer (app/services/department_service.py -> create_department)
  │    Applies business rules (trim name, check duplicate, start transaction)
  │
  ▼ 7. Repository & DB (app/repositories/department_repository.py + app/db/unit_of_work.py)
  │    Runs parameterized SQL -> commits transaction (or rolls back on error)
  │
  ▼ 8. Response / Error Handler (app/main.py)
       Returns clean Pydantic schema (or central JSON error) + logs duration & X-Request-ID
```

---

## 2. Why We Split Code Into 4 Layers (Instead of Putting Everything in Routes)

### What beginners usually write (and what breaks)
Putting SQL queries, password hashing, permission checks, and HTTP responses inside one route function:
- You cannot test business rules without starting FastAPI and a real database.
- The same duplicate-email or tenant check gets copy-pasted across 5 routes and drifts out of sync.
- Changing from one database or adding a background job means rewriting HTTP handlers.

### Why our code is split like this
1. **API Layer (`app/api/v1/endpoints/*.py`)** — *Only HTTP*:
   - Knows URLs, HTTP status codes (`201`, `200`), query params, and request/response schemas.
   - Contains **no SQL** (`select`, `Session`) and **no business rules**.
2. **Service Layer (`app/services/*.py`)** — *Only Business Rules*:
   - Knows company registration, login lockout, password policy, last-admin protection, and soft-delete guards.
   - Knows **nothing about HTTP** (you will never see `FastAPI`, `Request`, or `status.HTTP_*` inside `app/services/`).
3. **Repository Layer (`app/repositories/*.py`)** — *Only Database Access*:
   - Runs parameterized SQLAlchemy `select` / `add` / `delete` queries.
   - Contains **no business decisions** (a repository never decides whether a role can be removed; the service decides).
4. **Core & Models (`app/core/`, `app/models/`)** — *Shared Foundation*:
   - Config, JWT/bcrypt security, domain error classes, logging, guards, and SQLAlchemy table definitions.

---

## 3. Why Dependency Injection + `Protocol` + `UnitOfWork` Exist

### Look at `app/api/dependencies.py` and `app/repositories/interfaces.py`
`AuthService` does **not** import `SqlAlchemyUnitOfWork` directly. Instead, its constructor asks for `uow: UnitOfWorkProtocol`:

```python
class AuthService:
    def __init__(self, uow: UnitOfWorkProtocol, settings: Settings) -> None:
        self._uow = uow
        self._settings = settings
```

- **In production (FastAPI):** `app/api/dependencies.py` passes `SqlAlchemyUnitOfWork(db)` (real PostgreSQL).
- **In unit tests (`tests/unit/`):** tests pass `FakeUnitOfWork()` (plain Python dictionaries in memory).

### Why `UnitOfWork` (`with self._uow:`) is critical for multi-table operations
Look at `AuthService.register_company` (`app/services/auth_service.py`): it inserts into **4 tables** in one flow:
1. `companies`
2. `employees`
3. `users`
4. `user_roles` (`ADMIN` + `EMPLOYEE`)

**What happens if step 4 fails without `UnitOfWork`?**  
Steps 1–3 stay saved in PostgreSQL, leaving an orphan company and employee with no login roles.

**How `SqlAlchemyUnitOfWork` (`app/db/unit_of_work.py`) solves this:**
- Everything inside `with self._uow:` shares one database transaction.
- Only `flush()` runs during `create()` (so PostgreSQL generates `id` for the next step without committing yet).
- When the `with` block exits cleanly, `__exit__` calls `commit()`.
- If **any** exception happens inside the `with` block, `__exit__` calls `rollback()`, wiping all 4 inserts cleanly.
- If PostgreSQL raises a race-condition `IntegrityError`, `_map_integrity_error` translates constraint names (like `uq_companies_email` or `uq_departments_company_name`) into domain errors (`409`).

---

## 4. Why Models (`app/models/`) and Schemas (`app/schemas/`) Are Separate

- **`app/models/`** represents **database tables**. `User` has `password_hash`, `failed_login_attempts`, and `locked_until`.
- **`app/schemas/`** represents **API input/output contracts**. `UserSummary` only has safe fields (`id`, `employeeId`, `companyId`, `username`, `email`, `isActive`, `mustChangePassword`, `roles`).

**Why never return ORM models directly from FastAPI?**
1. Returning an ORM `User` could accidentally leak `password_hash` or `failed_login_attempts` in JSON.
2. Changing a database column name later would silently break frontend apps.
3. Input schemas let us block dangerous fields:
   - `RegisterCompanyRequest` sets `extra="forbid"`, so if an attacker sends `"role": "ADMIN"` in signup JSON, Pydantic immediately rejects it (`422`).
   - `CreateUserRequest` intentionally omits `companyId` (`extra="ignore"`), so `company_id` always comes from the verified JWT—never from user input.

---

## 5. Why Database Changes Use Alembic Migrations (Not `create_all()`)

Look at `alembic/versions/`:
1. `0001_create_auth_tables.py` — creates `companies`, `employees`, `roles`, `users`, `user_roles`.
2. `0002_seed_roles.py` — inserts `ADMIN`, `HR`, `MANAGER`, `EMPLOYEE` idempotently (`ON CONFLICT (name) DO NOTHING`).
3. `0003_add_remaining_hrms_tables.py` — alters `employees` to add HR columns and creates the remaining `25` tables.

**Why not just run `Base.metadata.create_all()`?**
- `create_all()` **only creates missing tables**; it cannot add columns (`ALTER TABLE`), add constraints, or seed data on an existing database.
- Alembic tracks the exact applied version in `alembic_version`, works step-by-step (`upgrade` and `downgrade`), and runs the exact same migrations in local dev, CI tests, and production.

**Why you see `BigInteger().with_variant(Integer, "sqlite")` on primary keys:**
- PostgreSQL auto-increments `BIGINT` (`BIGSERIAL`).
- SQLite only auto-increments `INTEGER PRIMARY KEY`.
- `.with_variant(Integer, "sqlite")` keeps `BIGINT` in PostgreSQL while letting integration tests run Alembic migrations on an isolated SQLite database with zero extra config.

---

## 6. Why Config Fails Fast at Startup (`app/core/config.py`)

In `Settings(BaseSettings)`:
- `JWT_SECRET_KEY: str = Field(..., min_length=32)` has **no default value**.
- `ACCESS_TOKEN_EXPIRE_MINUTES`, `MAX_FAILED_LOGIN_ATTEMPTS`, `LOCKOUT_DURATION_MINUTES`, and database credentials are all required and validated at startup.

**Why?** If a server boots with a missing or weak secret key (like `"secret"`), it is far safer to crash immediately at startup (`ValidationError`) than to run in production issuing forgeable tokens.

---

## 7. Why Security & Auth Work This Way (`app/core/security.py`, `auth_service.py`)

### A. Password Hashing (`bcrypt` cost 12)
- Plaintext passwords are never stored.
- `bcrypt` adds a unique random salt per password and runs deliberately slow key stretching (`rounds=12`), making brute-force cracking of a leaked database impractical.

### B. Same Generic Error on Login
- Both `"unknown email"` and `"wrong password"` raise `InvalidCredentialsError("Invalid email or password")` (`401`).
- **Why?** If an API says `"Email not found"` vs `"Wrong password"`, attackers can probe which emails exist in your system.

### C. Account Lockout (`failed_login_attempts` + `locked_until`)
- Each wrong password increments `failed_login_attempts`.
- On the 5th failure, `locked_until` is set to `now + 15 minutes` and saved **before** raising `AccountLockedError` (`423`).
- Notice how `login(..., now=...)` accepts an optional timestamp parameter: in production it defaults to `datetime.now(UTC)`, and in unit tests we pass `t0 + timedelta(minutes=16)` to test lock expiry instantly without `time.sleep(900)`.

### D. Two Token Types (`access` vs `password_change`)
When an admin/HR creates a user (`POST /users`) or resets their password (`POST /users/{id}/reset-password`):
- A random 12-character temporary password is generated via `secrets` (cryptographically secure, unlike `random`).
- `must_change_password` is set to `True`.
- When that user logs in, `AuthService.login` issues a **restricted token** (`token_type: "password_change"`, 15 min expiry).
- Look at `app/core/guards.py`:
  - Normal routes use `Depends(get_current_principal)` → rejects `token_type == "password_change"` with `403 PASSWORD_CHANGE_REQUIRED`.
  - Only `POST /auth/change-password` uses `Depends(get_password_change_principal)` → accepts the restricted token, updates the password, clears `must_change_password = False`, and returns a full 24-hour `access` token.

### E. Token Expiry (`1440` min = 24h) & `/auth/token-status`
- Every JWT embeds `"iat"` (issued at) and `"exp"` (expiration timestamp).
- `GET /api/v1/auth/token-status` calls `inspect_token(...)`:
  1. Verifies the JWT signature first (tampered tokens always return `reason: "INVALID_TOKEN"`, never `TOKEN_EXPIRED`).
  2. Checks expiration (`expired: true`, `reason: "TOKEN_EXPIRED"`).
  3. Checks PostgreSQL `user.is_active` (if an admin deactivated the user via `PUT /users/{id}/deactivate`, `token-status` returns `valid: false, reason: "ACCOUNT_INACTIVE"` so the frontend logs them out immediately).

---

## 8. Multi-Tenant Isolation & RBAC Guards

### Why `company_id` always comes from the JWT
Every endpoint reads `principal.company_id` (signed inside the JWT). Every repository query filters by `company_id`:
- `UserRepository.get_by_id_and_company(user_id, company_id)` joins `employees` and checks `Employee.company_id == company_id`.
- `DepartmentRepository.get_by_id_and_company(department_id, company_id)` checks `Department.company_id == company_id`.
- If Company A requests Company B's `user_id` or `department_id`, the database returns `None` → API returns `404 NOT_FOUND` (so Company A cannot even confirm whether that ID exists in Company B).

### Why `require_roles` is a reusable factory (`app/core/guards.py`)
```python
def require_roles(*allowed_roles: str):
    allowed_set = set(allowed_roles)
    def _role_guard(principal: TokenPayload = Depends(get_current_principal)) -> TokenPayload:
        if not allowed_set.intersection(principal.roles):
            raise InsufficientPermissionsError()
        return principal
    return _role_guard
```
Endpoints simply attach `Depends(require_roles("ADMIN", "HR"))`. If you add a new role like `"PAYROLL_ADMIN"` later, you only pass it into `require_roles(...)` without rewriting auth logic.

### Why specific safety rules exist in `UserService`, `DepartmentService`, and `DesignationService`
- **Every user always keeps `EMPLOYEE`** and **the last `ADMIN` cannot lose `ADMIN` or be deactivated**: prevents a company from locking itself out with zero administrators.
- **`ADMIN` cannot self-deactivate**: prevents accidental self-lockout.
- **`HR` cannot reset an `ADMIN`'s password**: prevents privilege escalation (otherwise `HR` could reset an `ADMIN`'s password and log in as `ADMIN`).
- **Soft delete + active-employee guard on Departments & Designations**: `DELETE /departments/{id}` and `DELETE /designations/{id}` flip `is_active = False` instead of deleting rows (preserving employee/payroll history), and block soft-deletion (`400 DEPARTMENT_HAS_EMPLOYEES` / `400 DESIGNATION_IN_USE`) while active employees are still assigned.

---

## 9. Central Error Format & `X-Request-ID` Logging

### Uniform Errors (`app/core/errors.py` + `app/main.py`)
Instead of returning `HTTPException(detail=...)` in 20 different shapes, services raise semantic `DomainError` subclasses (`DuplicateEmailError`, `AccountLockedError`, etc.) and `app/main.py` catches:
- `DomainError`
- `RequestValidationError` (`422`)
- `StarletteHTTPException` (`404`, `405`, etc.)
- Unexpected `Exception` (`500`, only returning safe generic text without leaking stack traces)

Every error returns one predictable shape:
```json
{
  "success": false,
  "code": "ERROR_CODE",
  "message": "Human-readable explanation"
}
```

### Request ID Tracing (`app/core/logging.py`)
`request_logging_middleware` generates a UUID (or reuses incoming `X-Request-ID`), stores it in Python's `ContextVar` (`request_id_ctx`), attaches `X-Request-ID` to the response headers, and formats logs as JSON. Every log line emitted during that request automatically includes the same `request_id`—making debugging concurrent users in production logs straightforward, while never logging passwords or tokens.

---

## 10. Why We Have Both Unit Tests and Integration Tests

| Test Type | Location | Database Used | What It Proves |
|---|---|---|---|
| **Unit tests** | `tests/unit/` | None (`FakeUnitOfWork` in memory) | Business rules, lockout math, password policy, rollback, last-admin, soft-delete guards run in milliseconds |
| **Integration tests** | `tests/integration/` | Fresh Alembic-migrated test DB (`tests/conftest.py`) | Real HTTP routing, JWT auth/RBAC, Pydantic validation, SQL queries, unique constraints, and cross-tenant isolation |

One command runs everything and reports service-layer coverage:
```powershell
python -m pytest --cov=app.services --cov-report=term-missing -v
```

# hr-nexus-backend

Multi-company HRMS backend built with **FastAPI**, **SQLAlchemy 2**, **Alembic**, and **PostgreSQL**.

## Architecture & Folder Structure

Dependencies point strictly inward (`API -> Service -> Repository -> Core/Models`):

```text
hr-nexus-backend/                  # Project root with env config, dependencies, and Alembic settings
├── alembic/                       # Versioned database migration environment
│   └── versions/                  # Ordered schema and seed migration scripts
├── app/                           # Main FastAPI application package
│   ├── core/                      # Env config validation, security (bcrypt/JWT), logging, errors, guards
│   ├── db/                        # SQLAlchemy Base, engine/session, and UnitOfWork transaction boundary
│   ├── models/                    # SQLAlchemy ORM models (companies, employees, roles, users, user_roles)
│   ├── repositories/              # Pure parameterized data access (no business logic)
│   ├── services/                  # Business rules, RBAC/lockout rules, and transaction boundaries
│   ├── schemas/                   # Pydantic request/response DTOs (separate from ORM models)
│   ├── api/                       # Dependency injection and HTTP routing
│   │   └── v1/endpoints/          # Thin HTTP route handlers (/api/v1)
│   └── main.py                    # App factory, request_id logging middleware, central error handlers
└── tests/                         # Automated test suite with shared fixtures and factories
    ├── unit/                      # Service-layer unit tests using fake repositories (no DB)
    └── integration/               # Endpoint tests against an isolated test DB migrated via Alembic
```

## Setup

1. Create and activate the virtual environment (Windows PowerShell):

```powershell
cd "d:\Backend Project\hr-nexus-backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

> If PowerShell blocks `Activate.ps1`, run once: `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

2. Configure `.env` (copy from `.env.example` if not present) and set your PostgreSQL password and JWT secret:

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_postgres_password
POSTGRES_DB=hr_nexus_db

JWT_SECRET_KEY=replace-with-a-strong-random-secret-key-min-32-chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
PASSWORD_CHANGE_TOKEN_EXPIRE_MINUTES=15
BCRYPT_COST=12
MAX_FAILED_LOGIN_ATTEMPTS=5
LOCKOUT_DURATION_MINUTES=15
```

3. Create the database in PostgreSQL and apply versioned migrations (creates tables + seeds `ADMIN`, `HR`, `MANAGER`, `EMPLOYEE`):

```sql
CREATE DATABASE hr_nexus_db;
```

```powershell
python -m alembic upgrade head
```

## Running the Server

```powershell
python -m uvicorn app.main:app --reload
```

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health check: http://127.0.0.1:8000/api/v1/health
- PostgreSQL health: http://127.0.0.1:8000/api/v1/health/db

## Running Tests

Run all unit + integration tests with service-layer coverage in one command:

```powershell
python -m pytest --cov=app.services --cov-report=term-missing -v
```

*(By default, integration tests run Alembic migrations against an isolated temporary SQLite DB. Set `TEST_DATABASE_URL` to run integration tests against a separate PostgreSQL test database.)*

## Example Requests (`/api/v1`)

### 1. Register Company (`POST /api/v1/auth/register-company`)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/register-company \
  -H "Content-Type: application/json" \
  -d '{
    "companyName": "Acme Corp",
    "companyEmail": "hr@acme.com",
    "firstName": "Alice",
    "lastName": "Admin",
    "email": "alice@acme.com",
    "username": "alice_admin",
    "password": "Password123"
  }'
```

### 2. Login (`POST /api/v1/auth/login`)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "alice@acme.com",
    "password": "Password123"
  }'
```

### 3. Change Password (`POST /api/v1/auth/change-password`)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/change-password \
  -H "Authorization: Bearer <ACCESS_OR_RESTRICTED_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "oldPassword": "<OLD_OR_TEMP_PASSWORD>",
    "newPassword": "NewPassword123"
  }'
```

### 4. Check Token Status (`GET /api/v1/auth/token-status`)
```bash
curl http://127.0.0.1:8000/api/v1/auth/token-status \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### 4. List Users (`GET /api/v1/users`) — `ADMIN` or `HR`
```bash
curl "http://127.0.0.1:8000/api/v1/users?limit=50&offset=0" \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>"
```

### 5. Create User (`POST /api/v1/users`) — `ADMIN` or `HR`
```bash
curl -X POST http://127.0.0.1:8000/api/v1/users \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "firstName": "John",
    "lastName": "Doe",
    "email": "john@acme.com",
    "phone": "555-0100",
    "employeeCode": "EMP-001",
    "joiningDate": "2026-11-27"
  }'
```

### 6. Deactivate / Activate User (`PUT /api/v1/users/{id}/deactivate` & `/activate`) — `ADMIN`
```bash
curl -X PUT http://127.0.0.1:8000/api/v1/users/2/deactivate \
  -H "Authorization: Bearer <ADMIN_TOKEN>"

curl -X PUT http://127.0.0.1:8000/api/v1/users/2/activate \
  -H "Authorization: Bearer <ADMIN_TOKEN>"
```

### 7. Reset User Password (`POST /api/v1/users/{id}/reset-password`) — `ADMIN` or `HR`
```bash
curl -X POST http://127.0.0.1:8000/api/v1/users/2/reset-password \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>"
```

### 8. List Roles (`GET /api/v1/roles`) — `ADMIN` or `HR`
```bash
curl http://127.0.0.1:8000/api/v1/roles \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>"
```

### 9. Assign Role (`POST /api/v1/users/{id}/roles`) — `ADMIN`
```bash
curl -X POST http://127.0.0.1:8000/api/v1/users/2/roles \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{ "role": "HR" }'
```

### 10. Remove Role (`DELETE /api/v1/users/{id}/roles/{roleId}`) — `ADMIN`
```bash
curl -X DELETE http://127.0.0.1:8000/api/v1/users/2/roles/2 \
  -H "Authorization: Bearer <ADMIN_TOKEN>"
```

### 11. Current Profile (`GET /api/v1/me`)
```bash
curl http://127.0.0.1:8000/api/v1/me \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### 12. Get Own Company (`GET /api/v1/company`)
```bash
curl http://127.0.0.1:8000/api/v1/company \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### 13. Update Own Company (`PUT /api/v1/company`) — `ADMIN`
```bash
curl -X PUT http://127.0.0.1:8000/api/v1/company \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme Corp Global",
    "email": "contact@acme.com",
    "phone": "+1-555-0199",
    "address": "100 Market Street, Suite 400",
    "website": "https://acme.com"
  }'
```

### 14. Departments (`POST/GET/PUT/DELETE /api/v1/departments`)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/departments \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{ "name": "Engineering", "description": "Product development" }'

curl "http://127.0.0.1:8000/api/v1/departments?search=eng&is_active=true" \
  -H "Authorization: Bearer <ACCESS_TOKEN>"

curl -X PUT http://127.0.0.1:8000/api/v1/departments/1 \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{ "name": "Core Engineering", "description": "Platform", "is_active": true }'

curl -X DELETE http://127.0.0.1:8000/api/v1/departments/1 \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>"

curl http://127.0.0.1:8000/api/v1/departments/1/employees \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### 15. Designations (`POST/GET/PUT/DELETE /api/v1/designations`)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/designations \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{ "title": "Software Engineer", "description": "Backend APIs", "level": "L3" }'

curl "http://127.0.0.1:8000/api/v1/designations?search=eng&level=L3&is_active=true" \
  -H "Authorization: Bearer <ACCESS_TOKEN>"

curl -X PUT http://127.0.0.1:8000/api/v1/designations/1 \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{ "title": "Senior Software Engineer", "description": "Lead APIs", "level": "L4", "is_active": true }'

curl -X DELETE http://127.0.0.1:8000/api/v1/designations/1 \
  -H "Authorization: Bearer <ADMIN_OR_HR_TOKEN>"
```

## Adding a New Module

1. **Models & Migration**: Add SQLAlchemy ORM models in `app/models/`, import them in `app/models/__init__.py`, and create a versioned migration via `python -m alembic revision --autogenerate -m "..."` + `python -m alembic upgrade head`.
2. **Schemas**: Add request/response Pydantic DTOs in `app/schemas/` (never expose ORM internals).
3. **Repository**: Define a `Protocol` in `app/repositories/interfaces.py`, implement parameterized queries scoped by `company_id` in `app/repositories/`, and attach it to `SqlAlchemyUnitOfWork` in `app/db/unit_of_work.py`.
4. **Service**: Implement business rules and `with self._uow:` transaction boundaries in `app/services/` using domain errors from `app/core/errors.py`.
5. **API**: Wire DI in `app/api/dependencies.py`, add thin endpoints guarded by `require_roles(...)` in `app/api/v1/endpoints/`, and include the router in `app/api/router.py`.
6. **Tests**: Add unit tests in `tests/unit/` (with fake repositories) and integration tests in `tests/integration/`.

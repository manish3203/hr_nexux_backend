# HR Nexus Backend — Complete Learning & Interview Guide

Welcome! This guide documents **every line of architecture, every API, every Python/FastAPI/SQLAlchemy concept, and interview prep** based strictly on the actual code currently implemented in `hr-nexus-backend`.

---

## 1. Project Analysis & Current Completion Status

Your backend is an **HR Management System (HRMS)** built with **FastAPI**, **SQLAlchemy 2**, **Alembic**, and **PostgreSQL**, designed for **multi-company (multi-tenant)** usage.

### Project Status Overview

| Module | Database Tables (ORM + Alembic) | Repositories / Services / APIs | Status |
|---|---|---|---|
| **Health & Root** | N/A | `GET /`, `GET /api/v1/health`, `GET /api/v1/health/db` | **Completed** |
| **Auth, Users & Roles** | `roles`, `users`, `user_roles` | Register company, login + lockout, change password, token status, user CRUD/status/reset, roles, `/me` | **Completed** |
| **Core / Organization** | `companies`, `departments`, `designations` | `GET/PUT /company`, full CRUD + soft delete for `/departments` and `/designations` | **Completed** |
| **Employees** | `employees`, `employee_addresses`, `employee_documents` | `employees` is used internally by Auth, Users, Departments, and Designations; no `/employees` CRUD, address, or document APIs yet | **Partially Implemented** |
| **Attendance** | `attendance`, `attendance_breaks`, `attendance_corrections` | None | **Schema Only (Not Implemented)** |
| **Leave Management** | `leave_types`, `leave_balances`, `leave_requests`, `leave_approvals`, `holidays` | None | **Schema Only (Not Implemented)** |
| **Payroll** | `salary_components`, `salary_structures`, `salary_structure_components`, `employee_salary_assignments`, `payroll_runs`, `payslips`, `payslip_items` | None | **Schema Only (Not Implemented)** |
| **Recruitment** | `job_openings`, `candidates`, `job_applications`, `interviews` | None | **Schema Only (Not Implemented)** |
| **System (Notifications & Audit)** | `notifications`, `audit_logs` | None | **Schema Only (Not Implemented)** |

> **Total implemented today:** `29` HTTP endpoints, `30` database tables (plus `alembic_version`), `5` services, `6` repositories, and `41` passing automated tests.

---

## 2. Backend Architecture

### 2.1 Complete Folder Structure

```text
hr-nexus-backend/
├── .env                          # Local secrets & config (ignored by git)
├── .env.example                  # Template showing required environment variables
├── alembic.ini                   # Alembic migration configuration
├── pyproject.toml                # Project metadata, dependencies, pytest config
├── requirements.txt              # Pip install dependencies
├── alembic/
│   ├── env.py                    # Connects Alembic to settings.sqlalchemy_database_url & Base.metadata
│   └── versions/
│       ├── 0001_create_auth_tables.py         # Creates companies, employees, roles, users, user_roles
│       ├── 0002_seed_roles.py                 # Seeds ADMIN, HR, MANAGER, EMPLOYEE roles
│       └── 0003_add_remaining_hrms_tables.py  # Adds remaining 25 tables + extra employee columns
├── app/
│   ├── main.py                   # FastAPI app factory, CORS, request_id middleware, error handlers
│   ├── core/                     # Shared infrastructure (config, security, errors, guards, logging)
│   ├── db/                       # Declarative Base, SQLAlchemy engine/session, SqlAlchemyUnitOfWork
│   ├── models/                   # SQLAlchemy ORM table classes (30 tables)
│   ├── repositories/             # Pure database query classes + Protocol interfaces
│   ├── services/                 # Business logic, rules, and transaction boundaries
│   ├── schemas/                  # Pydantic request/response DTO models
│   └── api/
│       ├── dependencies.py       # FastAPI Depends() wiring for UnitOfWork & Services
│       ├── router.py             # Registers all v1 routers
│       └── v1/endpoints/         # Thin HTTP route handlers
└── tests/
    ├── conftest.py               # Isolated Alembic-migrated test DB & shared fixtures/factories
    ├── test_health.py            # Root & health endpoint tests
    ├── test_models.py            # ORM table/column verification tests
    ├── unit/                     # Service tests using FakeUnitOfWork (no DB)
    └── integration/              # Full HTTP + DB tests using TestClient
```

### 2.2 Strict Layered Architecture & Data Flow

Your project follows **Clean / Layered Architecture** where dependencies point **inward only**:

```text
HTTP Request
   │
   ▼
[1] Middleware (app/main.py: request_logging_middleware)
   │  Generates/reads X-Request-ID, starts timer
   ▼
[2] Guard / Auth (app/core/guards.py: get_current_principal / require_roles)
   │  Decodes JWT, blocks password_change tokens, verifies role
   ▼
[3] Router / Endpoint (app/api/v1/endpoints/*.py)
   │  Validates Pydantic request schema -> calls Service
   ▼
[4] Service Layer (app/services/*.py)
   │  Enforces business rules -> opens `with self._uow:` transaction
   ▼
[5] Repository Layer (app/repositories/*.py)
   │  Executes parameterized SQLAlchemy queries against ORM Models
   ▼
[6] PostgreSQL Database
   │
   ▼  Response flows back: ORM Model -> Service DTO -> Pydantic Response Schema -> JSON
```

### 2.3 Model vs Schema vs Router vs Service vs Repository

| Layer | File Example | Job | What It Must NEVER Do |
|---|---|---|---|
| **Model** | `app/models/auth.py` (`User`) | Maps directly to a PostgreSQL table | Never return directly in API JSON (has `password_hash`) |
| **Schema** | `app/schemas/auth.py` (`UserSummary`) | Validates HTTP input and shapes safe JSON output | Never talk to the database |
| **Router** | `app/api/v1/endpoints/users.py` | Maps HTTP verb + URL to a service call & status code | Never write SQL or business rules |
| **Service** | `app/services/user_service.py` | Enforces business rules (lockout, last admin, duplicates) & transactions | Never import FastAPI `Request`/`HTTPException` or write raw SQL |
| **Repository** | `app/repositories/user_repository.py` | Runs SQLAlchemy queries (`select`, `add`, `delete`) | Never decide business permissions or HTTP codes |

---

## 3. Every Existing API Explained (`29` Endpoints)

### 3.1 Root & Health Endpoints

#### 1) Service Root — `GET /`
- **Purpose:** Quick check that the API server is running and links to Swagger `/docs`.
- **Payload / Params:** None.
- **Response (`200 OK`):** `{ "service": "hr-nexus-backend", "version": "0.1.0", "docs": "/docs" }`
- **DB Tables:** None.
- **Files:** `app/main.py` (`create_app` → `read_root`).
- **Execution Flow:** Request hits `read_root()` directly on `FastAPI` instance → reads `settings.APP_NAME` and `settings.APP_VERSION` → returns dict.
- **Why Created:** Standard root landing endpoint so hitting `http://127.0.0.1:8000/` does not return `404`.
- **HR Use Case:** Load balancers or developers opening the base URL immediately verify the service name and docs link.

#### 2) Service Health — `GET /api/v1/health`
- **Purpose:** Returns application metadata and whether the database is connected.
- **Payload / Params:** None.
- **Response (`200 OK`):** `HealthResponse` (`status`, `service`, `version`, `environment`, `database`: `"connected"`/`"disconnected"`, `database_name`).
- **DB Tables:** None (executes `SELECT 1` via `check_database_connection()`).
- **Files:** `app/api/v1/endpoints/health.py` (`health_check`), `app/schemas/health.py` (`HealthResponse`), `app/db/session.py` (`check_database_connection`).
- **Why Specific Logic Used:** Calls `check_database_connection()` which catches `SQLAlchemyError` so the endpoint returns `"disconnected"` cleanly instead of crashing with `500`.
- **HR Use Case:** Monitoring dashboards poll this to verify backend and DB status.

#### 3) PostgreSQL Health — `GET /api/v1/health/db`
- **Purpose:** Dedicated readiness probe that returns `200` when PostgreSQL responds and `503` when unavailable.
- **Payload / Params:** None.
- **Response (`200 OK` or `503 Service Unavailable`):** `DatabaseHealthResponse` (`status`, `database`, `detail`).
- **DB Tables:** None (`SELECT 1`).
- **Files:** `app/api/v1/endpoints/health.py` (`database_health_check`), `app/schemas/health.py` (`DatabaseHealthResponse`), `app/db/session.py`.
- **Why Specific Logic Used:** Injects FastAPI's `Response` object to set `response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE` when `is_connected` is `False` while still returning structured JSON.
- **HR Use Case:** Container orchestrators (Docker/Kubernetes) stop sending HR traffic if PostgreSQL goes down.

---

### 3.2 Authentication Endpoints (`/api/v1/auth`)

#### 4) Register Company — `POST /api/v1/auth/register-company`
- **Purpose:** Publicly onboard a new tenant company along with its first Employee and initial `ADMIN` user.
- **Access:** Public (no token).
- **Request Body (`RegisterCompanyRequest`):** `companyName`, `companyEmail`, `firstName`, `lastName`, `email`, `username`, `password`. (`extra="forbid"` rejects any `role` field.)
- **Response (`201 Created`, `RegisterCompanyResponse`):** `accessToken`, `tokenType`, `expiresIn`, `expiresAt`, `mustChangePassword` (`false`), `user` (`UserSummary`), `company` (`CompanySummary`).
- **DB Tables:** `companies`, `employees`, `users`, `roles`, `user_roles`.
- **Files:** `app/api/v1/endpoints/auth.py` (`register_company`), `app/schemas/auth.py`, `app/services/auth_service.py` (`AuthService.register_company`), `app/db/unit_of_work.py`, `app/repositories/*.py`, `app/core/security.py`.
- **Execution Flow:** Validate request → `validate_password_policy` → check duplicate company email, user email, username → fetch `ADMIN` & `EMPLOYEE` roles → hash password with `bcrypt` → inside `with self._uow:` create `Company`, `Employee` (`joining_date=today`), `User` (`must_change_password=False`), assign `ADMIN` + `EMPLOYEE` → commit → issue 24h access JWT.
- **Why Created & Why Written This Way:** Multi-table atomic transaction (`with self._uow:`) guarantees that if creating the user or assigning roles fails, the company and employee are rolled back completely.
- **HR Use Case:** A new client company signs up on HR Nexus and immediately becomes its own tenant administrator.

#### 5) Login — `POST /api/v1/auth/login`
- **Purpose:** Verify user credentials, enforce lockout rules, and issue either a normal `access` token or restricted `password_change` token.
- **Access:** Public.
- **Request Body (`LoginRequest`):** `email`, `password`.
- **Response (`200 OK`, `LoginResponse`):** `accessToken`, `tokenType`, `tokenScope` (`"access"` or `"password_change"`), `expiresIn`, `expiresAt`, `mustChangePassword`, `user`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Files:** `app/api/v1/endpoints/auth.py` (`login`), `app/services/auth_service.py` (`AuthService.login`), `app/core/security.py`.
- **Execution Flow:** Normalize email → look up user (if missing → `401 INVALID_CREDENTIALS`) → check `is_active` (if `False` → `403 ACCOUNT_INACTIVE`) → check `locked_until` (if future → `423 ACCOUNT_LOCKED`; if expired → reset counter) → `verify_password`:
  - Wrong password: increment `failed_login_attempts`; on 5th failure set `locked_until = now + 15m`; commit counter; raise `423` or `401`.
  - Valid password: reset `failed_login_attempts=0`, `locked_until=None`, set `last_login_at=now`, commit → load employee `company_id` + roles → if `must_change_password` issue restricted token (`15m`), else issue normal token (`24h`).
- **Why Generic Error:** Returning the exact same `"Invalid email or password"` for unknown emails and wrong passwords stops attackers from discovering valid employee emails.
- **HR Use Case:** Employees log in daily; new hires using a temporary password get forced into changing their password first.

#### 6) Change Password — `POST /api/v1/auth/change-password`
- **Purpose:** Change the logged-in user's password, clear `must_change_password`, and return a fresh 24h normal `access` token.
- **Access:** Authenticated (`get_password_change_principal` — accepts **both** restricted `password_change` tokens and normal `access` tokens).
- **Request Body (`ChangePasswordRequest`):** `oldPassword`, `newPassword`.
- **Response (`200 OK`, `ChangePasswordResponse`):** `accessToken`, `tokenType`, `expiresIn`, `expiresAt`, `mustChangePassword` (`false`), `user`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Files:** `app/api/v1/endpoints/auth.py` (`change_password`), `app/core/guards.py`, `app/services/auth_service.py` (`AuthService.change_password`).
- **Internal Checks:** Verifies `oldPassword` matches stored hash (`400 INVALID_OLD_PASSWORD`), rejects `newPassword == oldPassword` (`400 SAME_PASSWORD`), enforces password policy (`400 WEAK_PASSWORD`), hashes new password, clears `must_change_password` & lockout counters, and issues a normal `access` token.
- **HR Use Case:** A newly hired employee logs in with their temporary password and immediately sets their permanent password.

#### 7) Check Token Status — `GET /api/v1/auth/token-status`
- **Purpose:** Lets the frontend verify whether a stored Bearer token is valid, expired, tampered, or belongs to a deactivated user.
- **Access:** Optional Bearer header (`bearer_scheme = HTTPBearer(auto_error=False)`).
- **Request Params:** `Authorization: Bearer <token>` header.
- **Response (`200 OK`, `TokenStatusResponse`):** `valid`, `expired`, `reason` (`MISSING_TOKEN` / `INVALID_TOKEN` / `TOKEN_EXPIRED` / `ACCOUNT_INACTIVE` / `null`), `tokenScope`, `mustChangePassword`, `userId`, `employeeId`, `companyId`, `roles`, `expiresAt`, `remainingSeconds`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Files:** `app/api/v1/endpoints/auth.py` (`get_token_status`), `app/core/security.py` (`inspect_token`), `app/services/auth_service.py` (`AuthService.check_token_status`).
- **Why Written This Way:** `inspect_token` verifies the JWT signature **before** checking `ExpiredSignatureError` (so forged tokens never masquerade as expired), and then checks `user.is_active` in PostgreSQL so deactivated employees are logged out immediately.
- **HR Use Case:** Frontend checks session validity on page refresh and triggers automatic logout if expired or deactivated.

---

### 3.3 Company Endpoints (`/api/v1/company`)

#### 8) Get Own Company — `GET /api/v1/company`
- **Purpose:** Fetch the caller's own company details.
- **Access:** Any authenticated user with a normal `access` token (`get_current_principal`).
- **Payload / Params:** None (`company_id` read from JWT).
- **Response (`200 OK`, `CompanyDetailsResponse`):** `id`, `name`, `email`, `phone`, `address`, `website`, `isActive`, `createdAt`, `updatedAt`.
- **DB Tables:** `companies`.
- **Files:** `app/api/v1/endpoints/company.py` (`get_company`), `app/services/company_service.py` (`CompanyService.get_company`), `app/repositories/company_repository.py`, `app/schemas/company.py`.
- **HR Use Case:** Displays company profile/branding in the HR portal header or settings page.

#### 9) Update Own Company — `PUT /api/v1/company`
- **Purpose:** Update `name`, `email`, `phone`, `address`, and `website` for the caller's company. (No `DELETE /company` endpoint exists.)
- **Access:** `ADMIN` only (`require_roles(ROLE_ADMIN)`).
- **Request Body (`UpdateCompanyRequest`):** `name`, `email`, `phone`, `address`, `website`.
- **Response (`200 OK`, `CompanyDetailsResponse`):** Updated company fields.
- **DB Tables:** `companies`.
- **Files:** `app/api/v1/endpoints/company.py` (`update_company`), `app/services/company_service.py` (`CompanyService.update_company`), `app/repositories/company_repository.py`.
- **Internal Checks:** Normalizes email, checks if another company (`existing.id != company.id`) already owns that email → `409 DUPLICATE_EMAIL`. Keeping the same email succeeds.
- **HR Use Case:** Company admin updates official contact email, office address, or website.

---

### 3.4 Department Endpoints (`/api/v1/departments`)

#### 10) Create Department — `POST /api/v1/departments`
- **Purpose:** Create a new department in the caller's company.
- **Access:** `ADMIN`, `HR`.
- **Request Body (`CreateDepartmentRequest`):** `name`, `description` (optional).
- **Response (`201 Created`, `DepartmentResponse`):** `id`, `companyId`, `name`, `description`, `isActive`, `createdAt`, `updatedAt`.
- **DB Tables:** `departments`.
- **Files:** `app/api/v1/endpoints/departments.py` (`create_department`), `app/services/department_service.py`, `app/repositories/department_repository.py`, `app/schemas/department.py`.
- **Internal Checks:** Rejects blank name (`ValueError`), checks case-insensitive duplicate `(company_id, name)` → `409 DUPLICATE_DEPARTMENT`.
- **HR Use Case:** HR sets up `"Engineering"`, `"Sales"`, or `"Finance"` departments.

#### 11) List Departments — `GET /api/v1/departments`
- **Purpose:** List paginated departments for the caller's company with optional filters.
- **Access:** Any authenticated user (`get_current_principal`).
- **Query Params:** `search`, `is_active`, `limit` (`1..200`, default `50`), `offset` (`>=0`).
- **Response (`200 OK`, `DepartmentListResponse`):** `items` (`list[DepartmentResponse]`), `total`, `limit`, `offset`.
- **DB Tables:** `departments`.
- **Files:** `app/api/v1/endpoints/departments.py` (`list_departments`), `app/services/department_service.py`, `app/repositories/department_repository.py`.
- **Internal Logic:** Uses SQLAlchemy `ilike(f"%{search}%")` on `name` and `description` (parameterized query—safe from SQL injection).
- **HR Use Case:** Dropdowns and searchable directory of company departments.

#### 12) Get Department Detail — `GET /api/v1/departments/{department_id}`
- **Purpose:** Fetch a single department in the caller's company.
- **Access:** Any authenticated user.
- **Path Param:** `department_id` (`int`).
- **Response (`200 OK`, `DepartmentResponse`):** Single department object (or `404 NOT_FOUND` if missing/other company).
- **DB Tables:** `departments`.
- **Files:** `app/api/v1/endpoints/departments.py` (`get_department`), `app/services/department_service.py`.

#### 13) Update Department — `PUT /api/v1/departments/{department_id}`
- **Purpose:** Update `name`, `description`, and `is_active` of a company department.
- **Access:** `ADMIN`, `HR`.
- **Path Param:** `department_id`.
- **Request Body (`UpdateDepartmentRequest`):** `name`, `description`, `is_active` (accepts `is_active` or `isActive` via `AliasChoices`).
- **Response (`200 OK`, `DepartmentResponse`):** Updated department.
- **DB Tables:** `departments`.
- **Files:** `app/api/v1/endpoints/departments.py` (`update_department`), `app/services/department_service.py`.
- **Internal Checks:** Checks duplicate `(company_id, name)` excluding self (`existing.id != department.id`).

#### 14) Soft-Delete Department — `DELETE /api/v1/departments/{department_id}`
- **Purpose:** Soft-delete a department (`is_active = False`) if no active employees are assigned.
- **Access:** `ADMIN`, `HR`.
- **Path Param:** `department_id`.
- **Response (`200 OK`, `DepartmentDeleteResponse`):** `department`, `message`.
- **DB Tables:** `departments`, `employees`, `users`.
- **Files:** `app/api/v1/endpoints/departments.py` (`delete_department`), `app/services/department_service.py` (`soft_delete_department`), `app/repositories/employee_repository.py` (`count_active_by_department`).
- **Internal Checks:** Calls `count_active_by_department` (outer-joins `users` and checks `employment_status` not in `INACTIVE`/`TERMINATED`/`RESIGNED` and `user.is_active` not `False`). If `> 0`, raises `400 DEPARTMENT_HAS_EMPLOYEES`.
- **HR Use Case:** Prevents accidentally archiving `"Engineering"` while engineers still actively work in it.

#### 15) List Department Employees — `GET /api/v1/departments/{department_id}/employees`
- **Purpose:** List employees assigned to a specific department in the caller's company.
- **Access:** Any authenticated user.
- **Path Param:** `department_id`.
- **Response (`200 OK`, `DepartmentEmployeesResponse`):** `departmentId`, `companyId`, `employees` (`list[EmployeeSummary]`).
- **DB Tables:** `departments`, `employees`.
- **Files:** `app/api/v1/endpoints/departments.py` (`list_department_employees`), `app/services/department_service.py`, `app/repositories/employee_repository.py`.

---

### 3.5 Designation Endpoints (`/api/v1/designations`)

#### 16) Create Designation — `POST /api/v1/designations`
- **Purpose:** Create a job title/level within the caller's company.
- **Access:** `ADMIN`, `HR`.
- **Request Body (`CreateDesignationRequest`):** `title`, `description`, `level`.
- **Response (`201 Created`, `DesignationResponse`):** `id`, `companyId`, `title`, `description`, `level`, `isActive`, `createdAt`.
- **DB Tables:** `designations`.
- **Files:** `app/api/v1/endpoints/designations.py`, `app/services/designation_service.py`, `app/repositories/designation_repository.py`, `app/schemas/designation.py`.
- **Why In-Code Uniqueness:** The `designations` table has no DB unique constraint on `(company_id, title)`, so `DesignationService` checks `get_by_company_and_title` (case-insensitive) and raises `409 DUPLICATE_DESIGNATION`.

#### 17) List Designations — `GET /api/v1/designations`
- **Purpose:** List paginated designations with `search`, `level`, and `is_active` filters.
- **Access:** Any authenticated user.
- **Query Params:** `search`, `level`, `is_active`, `limit`, `offset`.
- **Response (`200 OK`, `DesignationListResponse`):** `items`, `total`, `limit`, `offset`.
- **DB Tables:** `designations`.
- **Files:** `app/api/v1/endpoints/designations.py`, `app/services/designation_service.py`, `app/repositories/designation_repository.py`.

#### 18) Get Designation Detail — `GET /api/v1/designations/{designation_id}`
- **Purpose:** Fetch a single designation in the caller's company.
- **Access:** Any authenticated user.
- **Response (`200 OK`, `DesignationResponse`):** Designation object (`404` if missing/cross-tenant).
- **DB Tables:** `designations`.

#### 19) Update Designation — `PUT /api/v1/designations/{designation_id}`
- **Purpose:** Update `title`, `description`, `level`, and `is_active`.
- **Access:** `ADMIN`, `HR`.
- **Request Body (`UpdateDesignationRequest`):** `title`, `description`, `level`, `is_active` (or `isActive`).
- **Response (`200 OK`, `DesignationResponse`):** Updated designation.
- **DB Tables:** `designations`.

#### 20) Soft-Delete Designation — `DELETE /api/v1/designations/{designation_id}`
- **Purpose:** Soft-delete (`is_active = False`) if no active employees hold this designation.
- **Access:** `ADMIN`, `HR`.
- **Response (`200 OK`, `DesignationDeleteResponse`):** `designation`, `message`.
- **DB Tables:** `designations`, `employees`, `users`.
- **Internal Checks:** Calls `EmployeeRepository.count_active_by_designation` (shares `_count_active_by_column` helper with departments). If `> 0`, raises `400 DESIGNATION_IN_USE`.

---

### 3.6 Users, Roles & Profile Endpoints (`/api/v1/users`, `/api/v1/roles`, `/api/v1/me`)

#### 21) List Company Users — `GET /api/v1/users`
- **Purpose:** List paginated users with their employee profile and roles for the caller's company.
- **Access:** `ADMIN`, `HR`.
- **Query Params:** `isActive` (`bool | None`), `limit`, `offset`.
- **Response (`200 OK`, `UserListResponse`):** `items` (`user`, `employee`), `total`, `limit`, `offset`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Files:** `app/api/v1/endpoints/users.py` (`list_users`), `app/services/user_service.py`, `app/repositories/user_repository.py`, `app/repositories/role_repository.py` (`get_roles_for_users`).
- **Why Written This Way:** `get_roles_for_users(user_ids)` loads roles for all returned users in **one** SQL `IN` query instead of running `N` separate queries (solves the **N+1 query problem**).

#### 22) Create User — `POST /api/v1/users`
- **Purpose:** Provision an employee and user account in the caller's company with a random 12-character temporary password.
- **Access:** `ADMIN`, `HR`.
- **Request Body (`CreateUserRequest`):** `firstName`, `lastName`, `email`, `phone`, `employeeCode`, `joiningDate`. (`companyId` is never read from body.)
- **Response (`201 Created`, `CreateUserResponse`):** `user`, `employee`, `temporaryPassword` (returned once only).
- **DB Tables:** `companies`, `employees`, `users`, `roles`, `user_roles`.
- **Files:** `app/api/v1/endpoints/users.py` (`create_user`), `app/services/user_service.py` (`UserService.create_user`), `app/core/security.py` (`generate_temporary_password`).
- **HR Use Case:** HR onboards a new hire and sends them their one-time temporary password.

#### 23) Deactivate User — `PUT /api/v1/users/{user_id}/deactivate`
- **Purpose:** Disable a user's login (`is_active = False`) without deleting historical HR records.
- **Access:** `ADMIN` only.
- **Response (`200 OK`, `UserStatusResponse`):** `user`, `message`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Safety Rules:** Blocks self-deactivation (`400 FORBIDDEN_USER_ACTION`) and blocks deactivating the last active `ADMIN` of the company (`count_active_company_users_with_role`).

#### 24) Activate User — `PUT /api/v1/users/{user_id}/activate`
- **Purpose:** Re-enable a deactivated user (`is_active = True`) and reset any login lockout (`failed_login_attempts=0`, `locked_until=None`).
- **Access:** `ADMIN` only.
- **Response (`200 OK`, `UserStatusResponse`):** `user`, `message`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.

#### 25) Reset User Password — `POST /api/v1/users/{user_id}/reset-password`
- **Purpose:** Issue a new 12-char temporary password for a user who forgot their password or is locked out.
- **Access:** `ADMIN`, `HR`.
- **Response (`200 OK`, `ResetPasswordResponse`):** `user`, `temporaryPassword`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.
- **Security Rule:** If the target user has `ADMIN` and the caller does not have `ADMIN` (e.g., `HR` tries to reset an `ADMIN`), raises `403 FORBIDDEN` to prevent privilege escalation.

#### 26) Assign Role — `POST /api/v1/users/{user_id}/roles`
- **Purpose:** Grant an extra role (`ADMIN`, `HR`, `MANAGER`) to a same-company user.
- **Access:** `ADMIN` only.
- **Request Body (`AssignRoleRequest`):** `{ "role": "HR" }`.
- **Response (`200 OK`, `UserRolesResponse`):** `userId`, `companyId`, `roles`.
- **DB Tables:** `users`, `employees`, `roles`, `user_roles`.
- **Internal Checks:** Rejects unknown role (`404`), cross-company user (`404`), or already assigned role (`409 ROLE_ALREADY_ASSIGNED`).

#### 27) Remove Role — `DELETE /api/v1/users/{user_id}/roles/{role_id}`
- **Purpose:** Revoke a role from a same-company user.
- **Access:** `ADMIN` only.
- **Response (`200 OK`, `UserRolesResponse`):** `userId`, `companyId`, `roles`.
- **DB Tables:** `users`, `employees`, `roles`, `user_roles`.
- **Safety Rules:** Never removes `EMPLOYEE` (`400 FORBIDDEN_ROLE_CHANGE`) and never removes `ADMIN` from the last `ADMIN` in the company (`count_company_users_with_role <= 1`).

#### 28) List System Roles — `GET /api/v1/roles`
- **Purpose:** Return all seeded roles (`id`, `name`, `description`) so clients/UI know valid role names and IDs.
- **Access:** `ADMIN`, `HR`.
- **Response (`200 OK`, `RoleListResponse`):** `roles` (`list[RoleSummary]`).
- **DB Tables:** `roles`.

#### 29) Get Current Profile — `GET /api/v1/me`
- **Purpose:** Return the logged-in user's account info, employee info, company ID, and roles.
- **Access:** Any authenticated user (`get_current_principal`).
- **Response (`200 OK`, `MeResponse`):** `user`, `employee`, `companyId`, `roles`.
- **DB Tables:** `users`, `employees`, `user_roles`, `roles`.

---

## 4. Python Concepts Used in Your Project

### 4.1 Variables and Data Types (`str`, `int`, `bool`, `None`, `date`, `datetime`, `Decimal`)
- **What it is:** Containers storing values of specific types.
- **Where used:** Everywhere—e.g. `app/core/config.py` (`str`, `int`, `bool`, `list[str]`), `app/models/leave.py` (`Decimal` for `allocated_days`, `date` for `start_date`, `datetime` for `created_at`).
- **Why in that file:** Money and leave days use `Decimal` (`Numeric`) instead of `float` because `0.1 + 0.2` in binary `float` produces `0.30000000000000004`!
- **What happens without it:** Payroll/leave rounding errors.
```python
# Simple example
days: Decimal = Decimal("1.5")

# In your project (app/models/leave.py)
used_days: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), default=Decimal("0"))
```

### 4.2 Functions, Parameters, Default Arguments, and Keyword-Only Parameters (`*`)
- **What it is:** Reusable blocks of code. Default arguments give fallback values (`limit: int = 50`). A `*` in parameter lists forces callers to pass remaining arguments by keyword name.
- **Where used:** `app/core/security.py` (`create_access_token(*, user_id, employee_id, ...)`), `app/services/department_service.py`.
- **Why used there:** `create_access_token` has 7 parameters; forcing keyword-only arguments makes it impossible to accidentally swap `user_id` and `company_id` by position.
```python
# Simple example
def greet(name: str = "User") -> str:
    return f"Hello, {name}"

# In your project (app/core/security.py)
def hash_password(password: str, cost: int = 12) -> str: ...
```

### 4.3 `*args` and `**kwargs`
- **What it is:** `*args` collects variable positional arguments into a `tuple`; `**kwargs` collects variable keyword arguments into a `dict`.
- **Where used:**
  - `app/core/guards.py`: `def require_roles(*allowed_roles: str)` lets callers pass 1, 2, or N roles (`require_roles("ADMIN")` or `require_roles("ADMIN", "HR")`).
  - `tests/integration/test_auth_api.py` & `app/repositories/user_repository.py`: `*filters` unpacks a list of SQLAlchemy filter clauses into `.where(*filters)`.
- **What happens without it:** `require_roles` would have to force callers to wrap single roles in `["ADMIN"]` every time.
```python
# Simple example
def log_tags(*tags: str, **meta: object) -> None: ...

# In your project (app/core/guards.py & app/repositories/user_repository.py)
def require_roles(*allowed_roles: str): ...
select(User, Employee).join(...).where(*filters)
```

### 4.4 OOP: Classes, Objects, Constructors (`__init__`)
- **What it is:** A `class` is a blueprint; an `object` is an instance created from it; `__init__` initializes its attributes.
- **Where used:** Services (`AuthService`, `UserService`, `DepartmentService`), Repositories (`UserRepository`), `SqlAlchemyUnitOfWork`, and `Settings`.
- **Why used there:** Services store `self._uow` and `self._settings` once in `__init__` so every method (`login`, `register_company`) reuses the injected dependencies.
```python
# In your project (app/services/company_service.py)
class CompanyService:
    def __init__(self, uow: UnitOfWorkProtocol) -> None:
        self._uow = uow
```

### 4.5 Inheritance, Encapsulation, Polymorphism, and Abstraction
1. **Inheritance:** `InvalidCredentialsError(DomainError)` in `app/core/errors.py` inherits from `DomainError(Exception)`, and `Company(Base)` inherits from `DeclarativeBase`. So one handler `@app.exception_handler(DomainError)` catches **all 15+** domain errors!
2. **Encapsulation:** `self._uow`, `self._session`, and private helpers like `_encode_token` / `_to_user_dto` hide internal details behind clean public methods.
3. **Polymorphism:** `SqlAlchemyUnitOfWork` and `FakeUnitOfWork` have the exact same methods (`__enter__`, `commit`, `rollback`, `.users`, `.roles`). `AuthService` calls `self._uow.users.get_by_email(...)` without knowing or caring which one it received!
4. **Abstraction (`Protocol`):** `app/repositories/interfaces.py` defines abstract method contracts (`UnitOfWorkProtocol`) using `typing.Protocol` (structural subtyping) without tying services to SQLAlchemy.

### 4.6 Decorators (`@`)
- **What it is:** Functions that wrap another function or class to add behavior.
- **Where used:**
  - `@router.post("/login")`, `@application.middleware("http")`, `@application.exception_handler(DomainError)` (register routes, middleware, and error handlers in FastAPI)
  - `@dataclass(frozen=True, slots=True)` (auto-generates `__init__`, `__eq__`, immutability for DTOs)
  - `@lru_cache` on `get_settings()` in `app/core/config.py` (reads `.env` once and caches the `Settings` object)
  - `@property` on `sqlalchemy_database_url` and `@model_validator(mode="after")` in `app/core/config.py`
  - `@asynccontextmanager` on `lifespan` in `app/main.py`
- **What happens without `@lru_cache`:** Every single API request would re-read and re-parse `.env` from disk.

### 4.7 Exception Handling (`try` / `except` / `finally` / `raise`)
- **What it is:** Catching runtime errors gracefully or raising custom exceptions when rules fail.
- **Where used:**
  - `app/db/session.py`: `get_db()` uses `try: yield db` + `finally: db.close()` so DB connections are **always** closed even if an endpoint crashes!
  - `app/main.py`: `request_logging_middleware` uses `try ... finally: request_id_ctx.reset(token)` so request IDs never leak between requests.
  - `app/core/security.py`: `decode_token` catches `jwt.PyJWTError` and raises `InvalidTokenError() from exc`.
- **What happens without `finally: db.close()`:** PostgreSQL connection pool leaks and eventually rejects all new requests!

### 4.8 Collections (`list`, `tuple`, `set`, `dict`)
- **`list`:** Ordered mutable sequences — `roles: list[str]`, `items: list[DepartmentResponse]`.
- **`tuple`:** Immutable sequences — `TokenPayload.roles: tuple[str, ...]`, `check_database_connection() -> tuple[bool, str | None]`.
- **`set`:** Unique unordered collection with $O(1)$ membership test — `allowed_set.intersection(principal.roles)` in `app/core/guards.py`.
- **`dict`:** Key-value lookup — `get_roles_for_users() -> dict[int, list[Role]]` in `app/repositories/role_repository.py`.

### 4.9 List & Dictionary Comprehensions and `lambda`
- **Where used:**
  - List comprehension: `[r.name for r in roles if r.name]` (`app/services/auth_service.py`)
  - Dict comprehension: `{uid: [] for uid in user_ids}` (`app/repositories/role_repository.py`)
  - Set comprehension: `{c.name for c in table.constraints if c.name}`
  - `lambda`: `sorted(self._store.values(), key=lambda d: d.id)` (`tests/unit/fakes.py`)

### 4.10 Context Managers (`with`)
- **What it is:** Objects with `__enter__` and `__exit__` that guarantee setup/cleanup (like opening a transaction and committing/rolling back).
- **Where used:** `with self._uow:` in services (`app/db/unit_of_work.py`), `with engine.connect() as connection:` (`app/db/session.py`), `with TestClient(app) as client:` (`tests/conftest.py`).

### 4.11 Type Hints, `TYPE_CHECKING`, and `ContextVar`
- **Type Hints:** `def get_company(self, *, company_id: int) -> CompanyDetailsDTO:` documents contracts, enables IDE autocomplete, and powers FastAPI/Pydantic automatic validation.
- **`if TYPE_CHECKING:`** (`app/models/company.py`, `employee.py`, `auth.py`): Lets type checkers see `Employee` / `User` / `Company` annotations without causing circular import crashes at runtime!
- **`ContextVar`** (`app/core/logging.py`): `request_id_ctx` stores the `request_id` safely per async task/thread without passing `request_id` into every service method.

### 4.12 `async` and `await`
- **What it is:** Cooperative multitasking keywords allowing Python to handle other requests while waiting on I/O.
- **Where used:** `lifespan`, `request_logging_middleware`, and exception handlers in `app/main.py` are `async def` and use `await call_next(request)`.
- **Why endpoints are `def` (sync) here:** Your DB driver (`psycopg` sync mode + `SessionLocal`) is synchronous; FastAPI automatically runs `def` endpoints in a worker threadpool so they do not block the event loop!

---

## 5. FastAPI Concepts Used in Your Project

| Concept | Where Used | Why Used |
|---|---|---|
| **`FastAPI()` App Factory** | `app/main.py` (`create_app`) | Lets tests call `create_app(settings=test_settings)` with isolated settings (`DEBUG=False`). |
| **`lifespan`** | `app/main.py` (`lifespan`) | Checks DB connectivity at startup and cleanly disposes `engine.dispose()` on shutdown. |
| **`APIRouter` & API Versioning** | `app/api/router.py`, `app/api/v1/endpoints/*.py` | Groups routes by feature (`/auth`, `/company`, `/departments`, `/designations`, `/users`, `/roles`) under `/api/v1` so `/api/v2` can be added later without breaking existing clients. |
| **Path & Query Params** | `users.py` (`user_id: int`, `limit: int = Query(50, ge=1, le=200)`), `departments.py` (`search`, `is_active`) | Automatically parses, type-converts, and validates URL segments and query filters. |
| **Pydantic `BaseModel`** | `app/schemas/*.py` | Validates request JSON (`EmailStr`, `Field(min_length=1)`), supports `AliasChoices("is_active", "isActive")`, blocks extra fields (`extra="forbid"`), and filters outgoing responses. |
| **Dependency Injection (`Depends`)** | `app/api/dependencies.py`, `app/core/guards.py` | Automatically builds `db → uow → service` per request and lets integration tests swap DB via `app.dependency_overrides`. |
| **Central Exception Handlers** | `app/main.py` (`@application.exception_handler`) | Converts `DomainError`, `RequestValidationError`, `StarletteHTTPException`, and `Exception` into one uniform JSON format `{ "success": false, "code": "...", "message": "..." }`. *(Note: your project raises `DomainError` subclasses instead of `HTTPException` directly in endpoints.)* |
| **Middleware (`@middleware("http")`)** | `app/main.py` (`request_logging_middleware`) | Wraps every request to attach `X-Request-ID` and log request latency. |
| **CORS (`CORSMiddleware`)** | `app/main.py` | Allows browser frontends (like `http://localhost:3000`, `http://localhost:5173`) configured in `.env` to call the API. |
| **`HTTPBearer` + JWT + `bcrypt`** | `app/core/guards.py`, `app/core/security.py` | Extracts `Authorization: Bearer <token>` and validates signed HS256 JWTs (`PyJWT`). *(Uses JSON `/auth/login` + `HTTPBearer` rather than form-based `OAuth2PasswordBearer`.)* |
| **Status Codes (`status.HTTP_*`)** | All endpoint decorators | Returns accurate HTTP semantics: `201` created, `200` ok, `400` rule error, `401` invalid token/login, `403` forbidden / password change required, `404` not found, `409` duplicate, `422` validation, `423` locked, `503` DB down. |

---

## 6. Database & SQLAlchemy Concepts

### 6.1 Core Building Blocks (`app/db/`)
- **Engine (`app/db/session.py`):** `create_engine(..., pool_pre_ping=True, pool_size=5, max_overflow=10)` manages a pool of reusable PostgreSQL connections. `pool_pre_ping=True` tests stale connections before using them.
- **Session & `SessionLocal`:** A `Session` is a temporary workspace for talking to the DB during one HTTP request (`autocommit=False`, `autoflush=False`). `get_db()` opens one per request and closes it in `finally`.
- **Declarative Base (`app/db/base.py`):** `class Base(DeclarativeBase)` is the parent class of all 30 ORM models, registering every table into `Base.metadata` so Alembic can inspect them.

### 6.2 Relationships Across Your HR Database

1. **One-to-One (`1:1`):**
   - `employees` ↔ `users`: `users.employee_id` is `NOT NULL`, has a `ForeignKey("employees.id")`, and a unique constraint `uq_users_employee` so one employee can have at most one login account.
2. **One-to-Many (`1:N`):**
   - `companies` → `employees`, `departments`, `designations`, `leave_types`, `holidays`, `salary_structures`, `payroll_runs`, `job_openings`
   - `employees` → `employee_addresses`, `employee_documents`, `attendance`, `leave_balances`, `leave_requests`, `payslips`
   - `departments` → `employees`, `designations` → `employees`
3. **Self-Referential Relationship:**
   - `employees.reporting_manager_id` → `employees.id` (an employee's manager is also an employee row).
4. **Many-to-Many (`M:N` via junction table):**
   - `users` ↔ `roles` through **`user_roles`** (`user_id` FK, `role_id` FK, unique `(user_id, role_id)` `uq_user_roles`), because one user can hold multiple roles (`ADMIN` + `EMPLOYEE`) and one role belongs to many users.

### 6.3 CRUD, Joins, Transactions & Loading
- **Parameterized CRUD (`app/repositories/*.py`):** Every query uses SQLAlchemy `select(...)`, `.where(...)`, `.ilike(...)`, `delete(...)`—values are always bound as SQL parameters (never string-concatenated), preventing SQL injection.
- **Joins:**
  - `UserRepository.get_by_id_and_company` joins `User` → `Employee` to filter by `Employee.company_id == company_id`.
  - `EmployeeRepository._count_active_by_column` uses `.outerjoin(User, User.employee_id == Employee.id)` so employees both *with* and *without* a user account are counted accurately.
- **Transactions (`SqlAlchemyUnitOfWork`):** Wraps multi-table operations (`register_company`, `create_user`) in one transaction (`flush()` for IDs, `commit()` on success, `rollback()` on failure).
- **Batch Loading vs Lazy Loading:** Instead of lazily querying `user.user_roles` in a loop (N+1 queries), `RoleRepository.get_roles_for_users(user_ids)` fetches all roles for a page of users in **one** `IN` query!

---

## 7. HR Project Business Logic (Implemented Modules Only)

1. **Auth, Onboarding & Security (`auth_service.py`, `user_service.py`):**
   - Public signup registers a company + initial employee + `ADMIN` user (`must_change_password=False`) in one transaction; nobody can choose roles at signup.
   - Admin/HR-created users receive a one-time 12-char temporary password (`must_change_password=True`), forcing password change via restricted token before using any other API.
   - 5 failed logins lock the account for 15 minutes; `GET /auth/token-status` exposes real-time validity, expiry, and `is_active` state.
2. **Roles & Permissions (`user_service.py`, `guards.py`):**
   - Every user always has `EMPLOYEE` (cannot be removed).
   - A company's last `ADMIN` cannot lose `ADMIN` and cannot be deactivated.
   - An `ADMIN` cannot self-deactivate; `HR` cannot reset an `ADMIN`'s password.
3. **Company Management (`company_service.py`):**
   - Any authenticated user can view their own company; only `ADMIN` can update profile details; email stays globally unique (`409`); deletion is disabled (`405`).
4. **Department & Designation Management (`department_service.py`, `designation_service.py`):**
   - `ADMIN`/`HR` create, update, and soft-delete; any authenticated user can list/search/view.
   - `(company_id, name)` on departments and `(company_id, title)` on designations are unique per company (`409`).
   - Soft delete is blocked (`400 DEPARTMENT_HAS_EMPLOYEES` / `400 DESIGNATION_IN_USE`) if active employees are still assigned.

> **Not yet implemented in code (DB tables exist only):** Employee CRUD/addresses/documents APIs, Attendance check-in/out/breaks/corrections, Leave requests/balances/approvals/holidays, Payroll structures/runs/payslips, Recruitment openings/candidates/interviews, and Notifications/Audit Logs.

---

## 8. Interview Preparation (Based on Your Actual Code)

### Level 1: Python Basics

**Q1. Why did you use `Decimal` (`Numeric`) instead of `float` for salary and leave days in `app/models/leave.py` and `app/models/payroll.py`?**
- **Simple Answer:** `float` has binary rounding inaccuracies (like `0.1 + 0.2 != 0.3`), whereas `Decimal` stores exact base-10 numbers.
- **Detailed Technical Explanation:** IEEE 754 `float` represents decimal fractions approximately in binary, causing penny/hour drift in payroll or leave balances. SQLAlchemy's `Numeric(14, 2)` maps to PostgreSQL `NUMERIC` and Python `decimal.Decimal` for exact arithmetic.
- **Project Example:** `app/models/leave.py` uses `Numeric(6, 2)` with `Decimal("0")` for `used_days`, and `app/models/payroll.py` uses `Numeric(14, 2)` for `gross_salary` and `net_salary`.
- **Follow-up:** What precision would you use for currency conversion rates vs final amounts?

**Q2. What does `try ... finally` do in `get_db()` in `app/db/session.py`?**
- **Simple Answer:** It guarantees `db.close()` runs even if an error happens during the API request.
- **Detailed Technical Explanation:** `get_db()` is a generator dependency (`yield db`). FastAPI executes everything before `yield` before the endpoint runs, and runs `finally` after the endpoint returns or raises an exception—preventing connection pool exhaustion.
- **Project Example:** `app/db/session.py` (`get_db`) and `app/main.py` (`request_logging_middleware` resetting `request_id_ctx`).
- **Follow-up:** Why is `try ... except` alone not enough if an unhandled exception occurs?

### Level 2: Python OOP

**Q3. Why did you create `UnitOfWorkProtocol` using `typing.Protocol` instead of inheriting from an ABC?**
- **Simple Answer:** `Protocol` lets any class with matching methods act as a `UnitOfWork` without needing to inherit from a base class.
- **Detailed Technical Explanation:** This is structural subtyping (static duck typing). `SqlAlchemyUnitOfWork` and `FakeUnitOfWork` share the same interface in `app/repositories/interfaces.py` without sharing runtime inheritance, keeping `tests/unit/fakes.py` decoupled from SQLAlchemy.
- **Project Example:** `AuthService.__init__(self, uow: UnitOfWorkProtocol, settings: Settings)`.
- **Follow-up:** How does `Protocol` differ from `abc.ABC` at runtime?

**Q4. How do you use Inheritance in `app/core/errors.py`?**
- **Simple Answer:** All business errors inherit from `DomainError`, so one central handler catches all of them.
- **Detailed Technical Explanation:** `InvalidCredentialsError`, `AccountLockedError`, `DepartmentHasEmployeesError`, etc. subclass `DomainError` and only override `code`, `message`, and `status_code`. In `app/main.py`, `@application.exception_handler(DomainError)` formats any subclass into `{ "success": false, "code": ..., "message": ... }`.
- **Project Example:** `app/core/errors.py` + `app/main.py` (`domain_error_handler`).
- **Follow-up:** What happens if an unhandled `RuntimeError` is raised instead of a `DomainError`?

### Level 3: FastAPI

**Q5. Why did you use FastAPI?**
- **Simple Answer:** It is fast, uses Python type hints for automatic validation, generates Swagger UI automatically, and has built-in Dependency Injection.
- **Detailed Technical Explanation:** Built on Starlette (ASGI) and Pydantic v2, FastAPI validates incoming JSON (`RegisterCompanyRequest`), serializes responses, injects dependencies (`Depends`), and builds OpenAPI docs (`/docs`, `/redoc`) from a single source of truth.
- **Project Example:** `app/main.py`, `app/api/v1/endpoints/*.py`.
- **Follow-up:** How does FastAPI handle synchronous `def` endpoints vs `async def` endpoints internally?

**Q6. Why did you use Pydantic, and what is the difference between SQLAlchemy models and Pydantic schemas?**
- **Simple Answer:** SQLAlchemy models represent database tables; Pydantic schemas validate and shape API request/response JSON.
- **Detailed Technical Explanation:** Separating them stops internal columns (`password_hash`, `failed_login_attempts`, `locked_until`) from leaking in API responses and lets you apply strict input rules (`extra="forbid"` on `RegisterCompanyRequest`, `EmailStr`, field length bounds) independently of DB columns.
- **Project Example:** `app/models/auth.py` (`User`) vs `app/schemas/auth.py` (`UserSummary`, `RegisterCompanyRequest`).
- **Follow-up:** Why does `CreateUserRequest` use `extra="ignore"` instead of `extra="forbid"`?

**Q7. What happens step-by-step when an API request reaches FastAPI in your project?**
- **Simple Answer:** Middleware assigns a `request_id`, FastAPI validates params/body and runs `Depends()` guards/services, the endpoint returns data, and middleware logs duration and adds `X-Request-ID`.
- **Detailed Technical Explanation:** ASGI receives the request → `CORSMiddleware` → `request_logging_middleware` sets `request_id_ctx` → route matching → `Depends` resolves `get_current_principal`/`require_roles` and `get_db → get_uow → service` → Pydantic validates request/response → `DomainError` or `RequestValidationError` caught by central handlers if raised → response returns with `X-Request-ID`.
- **Project Example:** `app/main.py`, `app/core/guards.py`, `app/api/dependencies.py`.
- **Follow-up:** Why do we use `async def` on `request_logging_middleware` while our endpoints are `def`?

**Q8. What is Dependency Injection (`Depends()`) and why do you use it everywhere?**
- **Simple Answer:** Instead of creating DB connections or services inside endpoints, FastAPI passes them in as parameters.
- **Detailed Technical Explanation:** `Depends()` decouples wiring from logic, manages per-request resource lifecycles (`get_db`), enforces reusable auth/RBAC (`require_roles("ADMIN", "HR")`), and enables `app.dependency_overrides` in `tests/conftest.py` to swap the production DB for an isolated test DB.
- **Project Example:** `app/api/dependencies.py`, `tests/conftest.py` (`client` fixture).
- **Follow-up:** How does `require_roles(*allowed_roles)` work as a dependency factory?

**Q9. What is the difference between `PUT` and `PATCH`, and how did you implement updates?**
- **Simple Answer:** `PUT` replaces the resource fields sent in a full update payload; `PATCH` applies a partial update to only specified fields.
- **Detailed Technical Explanation:** In `PUT /company`, `PUT /departments/{id}`, and `PUT /designations/{id}`, required resource fields like `name` or `title` are sent in `UpdateCompanyRequest` / `UpdateDepartmentRequest` / `UpdateDesignationRequest` (idempotent full update), whereas `PATCH` typically uses all-optional fields with `exclude_unset=True`.
- **Project Example:** `app/api/v1/endpoints/company.py` (`update_company`), `app/schemas/company.py` (`UpdateCompanyRequest`).
- **Follow-up:** How would you convert `UpdateCompanyRequest` to support `PATCH` without wiping omitted fields to `None`?

### Level 4: SQL and PostgreSQL

**Q10. How does your project prevent SQL injection and duplicate records?**
- **Simple Answer:** Parameterized SQLAlchemy queries prevent SQL injection, and composite unique constraints + service checks prevent duplicates.
- **Detailed Technical Explanation:** All queries pass values via bound parameters (`select(Department).where(Department.company_id == company_id)`), never string formatting. Uniqueness is enforced by PostgreSQL constraints (`uq_companies_email`, `uq_departments_company_name`, `uq_employees_company_code`, `uq_employees_company_email`, `uq_users_username`, `uq_user_roles`) and mapped to `409` in `SqlAlchemyUnitOfWork._map_integrity_error`, plus in-code case-insensitive checks for `designations`.
- **Project Example:** `alembic/versions/0001_create_auth_tables.py`, `app/db/unit_of_work.py`.
- **Follow-up:** Why did `departments` use a composite unique constraint `(company_id, name)` instead of a global unique constraint on `name`?

**Q11. How would you prevent duplicate employee check-ins on the same day in PostgreSQL?** *(Schema exists; API not yet built)*
- **Simple Answer:** Your `attendance` table already has a composite unique constraint on `(employee_id, attendance_date)`.
- **Detailed Technical Explanation:** In `alembic/versions/0003_add_remaining_hrms_tables.py`, `attendance` defines `UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_emp_date")`. When you build the Attendance API later, both a service-level check and this DB constraint guarantee an employee cannot accidentally insert two check-in rows for the same date even under concurrent requests.
- **Project Example:** `app/models/attendance.py` (`uq_attendance_emp_date`).
- **Follow-up:** Why is a DB unique constraint still necessary even if your service checks `if exists:` first?

### Level 5: SQLAlchemy and ORM

**Q12. How do you manage database sessions and avoid N+1 queries?**
- **Simple Answer:** `get_db()` creates one session per request and closes it in `finally`; `RoleRepository.get_roles_for_users` fetches roles in a single batch query.
- **Detailed Technical Explanation:** Loading roles inside a `for user in users:` loop executes `1 + N` queries. `get_roles_for_users(user_ids)` runs one `SELECT ... WHERE user_id IN (...)` query and maps results in Python before building DTOs.
- **Project Example:** `app/db/session.py`, `app/repositories/role_repository.py` (`get_roles_for_users`), `app/services/user_service.py` (`list_users`).
- **Follow-up:** What is the difference between `session.flush()` and `session.commit()` in your repositories vs `UnitOfWork`?

### Level 6: Authentication and Security

**Q13. How does JWT authentication work in your project, including `must_change_password` and `/auth/token-status`?**
- **Simple Answer:** Login verifies `bcrypt` password, signs an HS256 JWT with `userId`, `employeeId`, `companyId`, `roles`, `token_type`, and `exp`, and every protected route verifies the signature and expiry.
- **Detailed Technical Explanation:** `create_access_token` issues a 24-hour (`1440` min) `access` token; `create_password_change_token` issues a 15-minute `password_change` token when `must_change_password=True`. `get_current_principal` blocks `password_change` tokens (`403 PASSWORD_CHANGE_REQUIRED`), while `/auth/change-password` accepts them and upgrades the user to a normal token. `GET /auth/token-status` inspects signature, expiry, and `user.is_active` for clean auto-logout.
- **Project Example:** `app/core/security.py`, `app/core/guards.py`, `app/services/auth_service.py`.
- **Follow-up:** Why is `JWT_SECRET_KEY` validated to be at least 32 characters at startup, and what happens if a user is deactivated before their 24h JWT expires?

### Level 7: Backend Architecture

**Q14. Why does `app/services/` never import FastAPI or SQLAlchemy `Session` directly?**
- **Simple Answer:** To keep business logic independent of HTTP and database frameworks, making it reusable and fast to unit-test.
- **Detailed Technical Explanation:** Because `AuthService`, `UserService`, `CompanyService`, `DepartmentService`, and `DesignationService` depend only on `UnitOfWorkProtocol` and `Settings`, unit tests run without spinning up FastAPI or PostgreSQL and achieve `98%` service-layer coverage.
- **Project Example:** `app/services/*.py` + `tests/unit/*.py`.
- **Follow-up:** Where do database `IntegrityError` exceptions get converted into domain errors if services don't import SQLAlchemy?

### Level 8: Real-World HR Project Scenarios

**Q15. How do you prevent Company A from accessing or modifying Company B's users or departments?**
- **Simple Answer:** Every query uses `company_id` extracted from the verified JWT (`principal.company_id`), never from the request body.
- **Detailed Technical Explanation:** Even if a malicious user in Company A sends `POST /users` with `"companyId": 2` or calls `DELETE /departments/99` belonging to Company B, `CreateUserRequest` ignores `companyId`, and repository methods (`get_by_id_and_company`, `list_by_company`) filter strictly by `principal.company_id`, returning `404 NOT_FOUND` for cross-tenant IDs.
- **Project Example:** `app/repositories/user_repository.py`, `app/repositories/department_repository.py`, `tests/integration/test_users_api.py`.
- **Follow-up:** Why return `404` instead of `403` when Company A requests Company B's `department_id`?

**Q16. Why do `DELETE /departments/{id}`, `DELETE /designations/{id}`, and `PUT /users/{id}/deactivate` soft-delete instead of hard-deleting rows?**
- **Simple Answer:** Hard-deleting would break historical employee, attendance, leave, and payroll records or fail foreign-key constraints.
- **Detailed Technical Explanation:** Setting `is_active = False` revokes future usage (like login or assigning new items) while keeping historical payslips and audit trails valid. Additionally, `DepartmentService` and `DesignationService` check `count_active_by_department` / `count_active_by_designation` and block soft-deletion (`400`) while active employees are still assigned.
- **Project Example:** `app/services/department_service.py`, `app/services/designation_service.py`, `app/repositories/employee_repository.py`.
- **Follow-up:** How does `EmployeeRepository._count_active_by_column` determine whether an assigned employee is still active?

---

## 9. Personalized Learning Roadmap

### Python Concepts You Already Use
- Variables, type hints, `Decimal`, `date`/`datetime`, `dataclasses`, `ContextVar`
- Functions, keyword-only args (`*`), default args, `*args` (`require_roles`), `**kwargs`
- OOP (`class`, `__init__`, inheritance, encapsulation, `Protocol` polymorphism)
- Decorators (`@router.*`, `@lru_cache`, `@property`, `@asynccontextmanager`, `@model_validator`)
- `try/except/finally`, custom `DomainError` exceptions, context managers (`with`), comprehensions, `lambda`

### Python Concepts to Strengthen Next
- Generators and `yield` internals (deepen how `get_db()` and `pytest` fixtures work)
- Deep understanding of `async`/`await` event loops (useful when migrating to async SQLAlchemy + `asyncpg` / `psycopg` async)
- Python `functools` (`wraps`, `lru_cache`), `enum.StrEnum` (replacing string status literals like `"ADMIN"` / `"ACTIVE"`), and `pytest` fixtures/mocking

### FastAPI Concepts You Already Use
- `FastAPI()` app factory, `lifespan`, `APIRouter`, `/api/v1` versioning
- Path/query/body validation with Pydantic v2 (`ConfigDict`, `Field`, `AliasChoices`, `EmailStr`)
- `Depends()` DI, `HTTPBearer` JWT auth, `require_roles` RBAC, CORS, HTTP middleware, central exception handlers

### FastAPI Concepts to Learn Next
- BackgroundTasks (for sending welcome emails with temporary passwords or notifications asynchronously)
- File uploads (`UploadFile` + `File`) for `employee_documents` and candidate `resume_url`
- Rate limiting (protecting `/auth/login` and `/auth/register-company` at the IP/gateway level)
- `APIRouter` response caching & OpenAPI tags/examples

### Database Concepts You Already Use
- PostgreSQL + SQLAlchemy 2 ORM (`Mapped`, `mapped_column`, `DeclarativeBase`)
- `1:1`, `1:N`, self-referential, and `M:N` relationships + composite unique constraints
- Alembic versioned migrations + seed migrations (`ON CONFLICT DO NOTHING`)
- `UnitOfWork` transactions (`flush`/`commit`/`rollback`), joins, outer joins, batch loading (`IN`)

### Important Backend Concepts to Learn Next (As You Build the Remaining 75%)
1. **Employees Module (`app/models/employee.py`):** Full CRUD, assigning `department_id`, `designation_id`, `reporting_manager_id`, and file uploads for `employee_documents`.
2. **Attendance & Leave Modules:** Timezone-aware UTC timestamps, date-overlap validation for `leave_requests`, and atomic `leave_balances` deduction inside `UnitOfWork`.
3. **Payroll & Audit Logs:** Idempotent monthly `payroll_runs`, `Decimal` precision calculations, and writing `audit_logs` (`old_values`/`new_values` JSON diffs) inside the same transaction.
4. **Refresh Tokens & Token Revocation:** Short-lived access tokens + revocable refresh tokens in DB/Redis for instant multi-device logout.
5. **Async Database Access & CI/CD:** Running `pytest` + `alembic upgrade head` automatically in GitHub Actions against a PostgreSQL service container.

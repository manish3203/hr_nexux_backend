# HR Nexus Backend — Complete API & Postman Guide

All **29** endpoints currently built in **hr-nexus-backend** with ready-to-paste JSON payloads in exact execution order so you can test every feature and persist real data into PostgreSQL (`hr_nexus_db`).

---

## Setup Before Running in Postman

1. Start the server (with `(.venv)` active):
   ```powershell
   python -m uvicorn app.main:app --reload
   ```
2. Base URL: `http://127.0.0.1:8000`
3. In Postman:
   - For `POST` / `PUT` requests with JSON: **Body → raw → JSON**
   - For protected endpoints: **Authorization → Type: Bearer Token** → paste only the token string (do **not** type `Bearer`).

---

## Quick Token Reference (Save These as You Go)

| Variable | How you get it | Roles / Scope |
|---|---|---|
| `ADMIN_TOKEN` | Section 2.1 (`POST /auth/register-company`) | `ADMIN` + `EMPLOYEE` (`access`, 24h) |
| `RESTRICTED_TOKEN` | Section 6.5 (`POST /auth/login` with temp password) | `password_change` (15m, only `/auth/change-password`) |
| `HR_TOKEN` | Section 6.6 (`POST /auth/change-password` for Priya) | `EMPLOYEE` + `HR` (`access`, 24h) |
| `EMP_TOKEN` | Login + password change for Neha (`6.2` → `6.5` → `6.6`) | `EMPLOYEE` only (`access`, 24h) |

---

## 1. System & Health

### 1.1 Service Root
- **Method & URL:** `GET` `http://127.0.0.1:8000/`
- **Auth:** None

### 1.2 Service Health
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/health`
- **Auth:** None

### 1.3 PostgreSQL Database Health
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/health/db`
- **Auth:** None
- **Expected (`200 OK`):** `"status": "connected"`, `"database": "hr_nexus_db"`

---

## 2. Auth & Onboarding (Creates Initial Company + Admin)

### 2.1 Register Company & First `ADMIN`
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/auth/register-company`
- **Auth:** None
- **Body (`raw` → `JSON`):**
```json
{
  "companyName": "HR Nexus Tech",
  "companyEmail": "contact@hrnexustech.com",
  "firstName": "Alice",
  "lastName": "Admin",
  "email": "alice.admin@hrnexustech.com",
  "username": "alice_admin",
  "password": "Password123"
}
```
- **Save:** `accessToken` → **`ADMIN_TOKEN`** (expires in `86400`s / 24h). Alice is `user.id = 1` with `ADMIN` + `EMPLOYEE`.

### 2.2 Check Token Status (Auto Login / Logout Helper)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/auth/token-status`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Expected (`200 OK`):** `"valid": true`, `"expired": false`, `"tokenScope": "access"`, `"remainingSeconds": ~86400`

### 2.3 Get Current User Profile (`/me`)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/me`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**

---

## 3. Company Management

### 3.1 Get Own Company
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/company`
- **Auth:** Bearer Token → any authenticated user (`ADMIN_TOKEN`, `HR_TOKEN`, `EMP_TOKEN`)

### 3.2 Update Own Company (`ADMIN` only)
- **Method & URL:** `PUT` `http://127.0.0.1:8000/api/v1/company`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body (`raw` → `JSON`):**
```json
{
  "name": "HR Nexus Tech Pvt Ltd",
  "email": "hello@hrnexustech.com",
  "phone": "+91-9876543210",
  "address": "401 Tech Park, Bengaluru, India",
  "website": "https://hrnexustech.com"
}
```
*(Note: `DELETE /api/v1/company` is disabled and returns `405 Method Not Allowed`.)*

---

## 4. Departments

### 4.1 Create Department (`ADMIN`, `HR`)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/departments`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body 1 (Engineering):**
```json
{
  "name": "Engineering",
  "description": "Product and platform development"
}
```
- **Body 2 (Human Resources — send again to add a second department):**
```json
{
  "name": "Human Resources",
  "description": "People operations and hiring"
}
```
- **Save:** `id` of Engineering (e.g. `1`) and Human Resources (e.g. `2`).

### 4.2 List Departments (with Search & Active Filter)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/departments?search=eng&is_active=true&limit=50&offset=0`
- **Auth:** Bearer Token → any authenticated user

### 4.3 Get Department Detail
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/departments/1`
- **Auth:** Bearer Token → any authenticated user

### 4.4 Update Department (`ADMIN`, `HR`)
- **Method & URL:** `PUT` `http://127.0.0.1:8000/api/v1/departments/1`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body:**
```json
{
  "name": "Core Engineering",
  "description": "Backend, frontend, and cloud infrastructure",
  "is_active": true
}
```

### 4.5 List Employees in Department
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/departments/1/employees`
- **Auth:** Bearer Token → any authenticated user

### 4.6 Soft-Delete Department (`ADMIN`, `HR`)
- **Method & URL:** `DELETE` `http://127.0.0.1:8000/api/v1/departments/2`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- *(Sets `isActive: false`. If active employees are assigned to that department, returns `400 DEPARTMENT_HAS_EMPLOYEES`.)*

---

## 5. Designations

### 5.1 Create Designation (`ADMIN`, `HR`)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/designations`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body 1:**
```json
{
  "title": "Software Engineer",
  "description": "Full-stack and API engineering",
  "level": "L3"
}
```
- **Body 2:**
```json
{
  "title": "HR Manager",
  "description": "HR operations lead",
  "level": "M1"
}
```

### 5.2 List Designations (with Search, Level & Active Filters)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/designations?search=eng&level=L3&is_active=true&limit=50&offset=0`
- **Auth:** Bearer Token → any authenticated user

### 5.3 Get Designation Detail
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/designations/1`
- **Auth:** Bearer Token → any authenticated user

### 5.4 Update Designation (`ADMIN`, `HR`)
- **Method & URL:** `PUT` `http://127.0.0.1:8000/api/v1/designations/1`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body:**
```json
{
  "title": "Senior Software Engineer",
  "description": "Senior backend architecture and mentoring",
  "level": "L4",
  "is_active": true
}
```

### 5.5 Soft-Delete Designation (`ADMIN`, `HR`)
- **Method & URL:** `DELETE` `http://127.0.0.1:8000/api/v1/designations/2`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- *(Sets `isActive: false`. Blocked with `400 DESIGNATION_IN_USE` if active employees hold it.)*

---

## 6. Users & Role Management

### 6.1 List Available System Roles (`ADMIN`, `HR`)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/roles`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Returns:** `1 = ADMIN`, `2 = HR`, `3 = MANAGER`, `4 = EMPLOYEE`

### 6.2 Create Users (`ADMIN`, `HR`)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/users`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**

**User 2 (Priya — will become HR):**
```json
{
  "firstName": "Priya",
  "lastName": "Sharma",
  "email": "priya.hr@hrnexustech.com",
  "phone": "9876543211",
  "employeeCode": "EMP-002",
  "joiningDate": "2026-12-01"
}
```
> Save `user.id` (`2`) and **`PRIYA_TEMP_PASSWORD`**.

**User 3 (Rahul — will become MANAGER):**
```json
{
  "firstName": "Rahul",
  "lastName": "Verma",
  "email": "rahul.manager@hrnexustech.com",
  "phone": "9876543212",
  "employeeCode": "EMP-003",
  "joiningDate": "2026-12-01"
}
```

**User 4 (Neha — EMPLOYEE only):**
```json
{
  "firstName": "Neha",
  "lastName": "Patel",
  "email": "neha.emp@hrnexustech.com",
  "phone": "9876543213",
  "employeeCode": "EMP-004",
  "joiningDate": "2026-12-01"
}
```
> Save `user.id` (`4`) and **`NEHA_TEMP_PASSWORD`**.

### 6.3 List Company Users (`ADMIN`, `HR`)
- **Method & URL:** `GET` `http://127.0.0.1:8000/api/v1/users?limit=50&offset=0`
- **Optional filter:** `GET` `http://127.0.0.1:8000/api/v1/users?isActive=true`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**

### 6.4 Assign Roles (`ADMIN` only)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/users/2/roles`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Assign `HR` to Priya (`user 2`):**
```json
{
  "role": "HR"
}
```
- **Assign `MANAGER` to Rahul (`POST .../users/3/roles`):**
```json
{
  "role": "MANAGER"
}
```

### 6.5 Login with Temporary Password → Restricted Token Flow
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/auth/login`
- **Auth:** None
- **Body:**
```json
{
  "email": "priya.hr@hrnexustech.com",
  "password": "<PRIYA_TEMP_PASSWORD>"
}
```
- **Expected (`200 OK`):** `"mustChangePassword": true`, `"tokenScope": "password_change"`. Copy `accessToken` → **`RESTRICTED_TOKEN`**.
- *(Optional test: call `GET /api/v1/me` with `RESTRICTED_TOKEN` → returns `403 PASSWORD_CHANGE_REQUIRED`.)*

### 6.6 Change Password (Unlocks Normal 24h Access Token)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/auth/change-password`
- **Auth:** Bearer Token → **`RESTRICTED_TOKEN`**
- **Body:**
```json
{
  "oldPassword": "<PRIYA_TEMP_PASSWORD>",
  "newPassword": "PriyaNewPass123"
}
```
- **Save:** New `accessToken` → **`HR_TOKEN`**.

### 6.7 Reset User Password (`ADMIN`, `HR`)
- **Method & URL:** `POST` `http://127.0.0.1:8000/api/v1/users/4/reset-password`
- **Auth:** Bearer Token → **`HR_TOKEN`** *(or `ADMIN_TOKEN`; note `HR` cannot reset an `ADMIN`'s password)*
- **Body:** None
- **Expected (`200 OK`):** Returns a new 12-char `temporaryPassword` and sets `mustChangePassword: true` for Neha.

### 6.8 Deactivate User (`ADMIN` only)
- **Method & URL:** `PUT` `http://127.0.0.1:8000/api/v1/users/4/deactivate`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body:** None
- **Verify:** Calling `POST /auth/login` for `neha.emp@hrnexustech.com` returns `403 ACCOUNT_INACTIVE`, and `GET /auth/token-status` with Neha's token returns `valid: false, reason: "ACCOUNT_INACTIVE"`.

### 6.9 Activate User (`ADMIN` only)
- **Method & URL:** `PUT` `http://127.0.0.1:8000/api/v1/users/4/activate`
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Body:** None
- **Expected (`200 OK`):** Restores `isActive: true` and clears any login lock.

### 6.10 Remove Role (`ADMIN` only)
- **Method & URL:** `DELETE` `http://127.0.0.1:8000/api/v1/users/3/roles/3` *(removes `MANAGER` `roleId = 3` from Rahul `userId = 3`)*
- **Auth:** Bearer Token → **`ADMIN_TOKEN`**
- **Protection rules:**
  - Removing `EMPLOYEE` (`roleId = 4`) → `400 FORBIDDEN_ROLE_CHANGE`
  - Removing `ADMIN` (`roleId = 1`) from Alice when she is the only admin → `400 FORBIDDEN_ROLE_CHANGE`

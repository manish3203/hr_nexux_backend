# hr-nexus-backend

FastAPI backend service for **HR Nexus** with PostgreSQL support via SQLAlchemy 2 and `psycopg`.

## Project Structure

```text
hr-nexus-backend/
├── app/
│   ├── api/
│   │   ├── router.py
│   │   └── v1/endpoints/health.py
│   ├── core/config.py
│   ├── db/
│   │   ├── base.py
│   │   ├── init_db.py
│   │   └── session.py
│   ├── models/
│   │   ├── auth.py
│   │   ├── employee.py
│   │   └── organization.py
│   ├── schemas/health.py
│   ├── services/
│   └── main.py
├── tests/
│   ├── test_health.py
│   └── test_models.py
├── .env
├── .env.example
├── pyproject.toml
└── requirements.txt
```

## Setup

```powershell
cd hr-nexus-backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## PostgreSQL Configuration

1. Create the PostgreSQL database (for example in `psql` or pgAdmin):

```sql
CREATE DATABASE hr_nexus_db;
```

2. Update `.env` with your PostgreSQL credentials if different from the defaults:

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=hr_nexus_db
```

## Create Tables & Seed Data

Run this after adding new tables, models, or seed data (safe to re-run; creates new tables and inserts missing default roles `ADMIN`, `HR`, `MANAGER`, `EMPLOYEE`):

With `(.venv)` activated:

```powershell
python -m app.db.init_db
```

Or without activating `.venv`:

```powershell
.\.venv\Scripts\python.exe -m app.db.init_db
```

> Note: `Base.metadata.create_all` creates **new** tables that do not exist yet. If you modify columns on an existing table later, update the table schema or use migrations (e.g., Alembic).

## Run Development Server

### PowerShell (with `(.venv)` active)

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```

> Note: Use `python -m uvicorn ...` (and `python -m pytest ...`) instead of `uvicorn` / `pytest` directly if Windows Application Control blocks `.exe` shims in `.venv\Scripts\`.

If PowerShell blocks `Activate.ps1` with a script execution error, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Or run without activating `.venv`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Interactive API docs and health endpoints:
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Service health: http://127.0.0.1:8000/api/v1/health
- PostgreSQL health: http://127.0.0.1:8000/api/v1/health/db

## Run Tests

With `(.venv)` activated:

```powershell
python -m pytest -v
```

Or without activating `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

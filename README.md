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
│   │   └── session.py
│   ├── models/
│   ├── schemas/health.py
│   ├── services/
│   └── main.py
├── tests/test_health.py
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

## Run Development Server

### PowerShell (activate `.venv` and run `uvicorn`)

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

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

With `.venv` activated:

```powershell
pytest -v
```

Or without activating `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

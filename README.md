# hr-nexus-backend

FastAPI backend service for **HR Nexus**.

## Project Structure

```text
hr-nexus-backend/
├── app/
│   ├── api/
│   │   ├── router.py
│   │   └── v1/endpoints/health.py
│   ├── core/config.py
│   ├── models/
│   ├── schemas/health.py
│   ├── services/
│   └── main.py
├── tests/test_health.py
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
Copy-Item .env.example .env
```

## Run Development Server

```powershell
uvicorn app.main:app --reload
```

Interactive API docs:
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health check: http://127.0.0.1:8000/api/v1/health

## Run Tests

```powershell
pytest
```

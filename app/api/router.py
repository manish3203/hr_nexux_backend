"""Top-level API v1 router registration."""

from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.company import router as company_router
from app.api.v1.endpoints.departments import router as departments_router
from app.api.v1.endpoints.designations import router as designations_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.me import router as me_router
from app.api.v1.endpoints.roles import router as roles_router
from app.api.v1.endpoints.users import router as users_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(company_router)
api_router.include_router(departments_router)
api_router.include_router(designations_router)
api_router.include_router(users_router)
api_router.include_router(roles_router)
api_router.include_router(me_router)

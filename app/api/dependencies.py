"""FastAPI dependency injection providers for repositories and services."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.db.unit_of_work import SqlAlchemyUnitOfWork
from app.repositories.interfaces import UnitOfWorkProtocol
from app.services.auth_service import AuthService
from app.services.company_service import CompanyService
from app.services.department_service import DepartmentService
from app.services.designation_service import DesignationService
from app.services.user_service import UserService


def get_uow(db: Session = Depends(get_db)) -> UnitOfWorkProtocol:
    """Provide a request-scoped UnitOfWork backed by the database session."""
    return SqlAlchemyUnitOfWork(db)


def get_auth_service(
    uow: UnitOfWorkProtocol = Depends(get_uow),
    settings: Settings = Depends(get_settings),
) -> AuthService:
    """Inject UnitOfWork and validated Settings into AuthService."""
    return AuthService(uow=uow, settings=settings)


def get_user_service(
    uow: UnitOfWorkProtocol = Depends(get_uow),
    settings: Settings = Depends(get_settings),
) -> UserService:
    """Inject UnitOfWork and validated Settings into UserService."""
    return UserService(uow=uow, settings=settings)


def get_company_service(
    uow: UnitOfWorkProtocol = Depends(get_uow),
) -> CompanyService:
    """Inject UnitOfWork into CompanyService."""
    return CompanyService(uow=uow)


def get_department_service(
    uow: UnitOfWorkProtocol = Depends(get_uow),
) -> DepartmentService:
    """Inject UnitOfWork into DepartmentService."""
    return DepartmentService(uow=uow)


def get_designation_service(
    uow: UnitOfWorkProtocol = Depends(get_uow),
) -> DesignationService:
    """Inject UnitOfWork into DesignationService."""
    return DesignationService(uow=uow)

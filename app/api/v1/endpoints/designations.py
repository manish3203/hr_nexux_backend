"""Designation CRUD and soft-delete HTTP endpoints."""

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import get_designation_service
from app.core.guards import ROLE_ADMIN, ROLE_HR, get_current_principal, require_roles
from app.core.security import TokenPayload
from app.schemas.designation import (
    CreateDesignationRequest,
    DesignationDeleteResponse,
    DesignationListResponse,
    DesignationResponse,
    UpdateDesignationRequest,
)
from app.services.designation_service import DesignationDTO, DesignationService

router = APIRouter(prefix="/designations", tags=["Designations"])


def _to_designation_response(dto: DesignationDTO) -> DesignationResponse:
    return DesignationResponse(
        id=dto.id,
        companyId=dto.company_id,
        title=dto.title,
        description=dto.description,
        level=dto.level,
        isActive=dto.is_active,
        createdAt=dto.created_at,
    )


@router.post(
    "",
    response_model=DesignationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new designation (ADMIN, HR)",
)
def create_designation(
    body: CreateDesignationRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    designation_service: DesignationService = Depends(get_designation_service),
) -> DesignationResponse:
    """Create a designation within the caller's company."""
    result = designation_service.create_designation(
        company_id=principal.company_id,
        title=body.title,
        description=body.description,
        level=body.level,
    )
    return _to_designation_response(result)


@router.get(
    "",
    response_model=DesignationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List designations in the caller's company",
)
def list_designations(
    search: str | None = Query(default=None),
    level: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: TokenPayload = Depends(get_current_principal),
    designation_service: DesignationService = Depends(get_designation_service),
) -> DesignationListResponse:
    """List designations scoped to the caller's company with search, level, and status filters."""
    result = designation_service.list_designations(
        company_id=principal.company_id,
        search=search,
        level=level,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return DesignationListResponse(
        items=[_to_designation_response(item) for item in result.items],
        total=result.total,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{designation_id}",
    response_model=DesignationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get designation details",
)
def get_designation(
    designation_id: int,
    principal: TokenPayload = Depends(get_current_principal),
    designation_service: DesignationService = Depends(get_designation_service),
) -> DesignationResponse:
    """Fetch a single designation within the caller's company."""
    result = designation_service.get_designation(
        company_id=principal.company_id,
        designation_id=designation_id,
    )
    return _to_designation_response(result)


@router.put(
    "/{designation_id}",
    response_model=DesignationResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a designation (ADMIN, HR)",
)
def update_designation(
    designation_id: int,
    body: UpdateDesignationRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    designation_service: DesignationService = Depends(get_designation_service),
) -> DesignationResponse:
    """Update designation title, description, level, and active status."""
    result = designation_service.update_designation(
        company_id=principal.company_id,
        designation_id=designation_id,
        title=body.title,
        description=body.description,
        level=body.level,
        is_active=body.is_active,
    )
    return _to_designation_response(result)


@router.delete(
    "/{designation_id}",
    response_model=DesignationDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a designation (ADMIN, HR)",
)
def delete_designation(
    designation_id: int,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    designation_service: DesignationService = Depends(get_designation_service),
) -> DesignationDeleteResponse:
    """Soft-delete a designation if no active employees are assigned."""
    result = designation_service.soft_delete_designation(
        company_id=principal.company_id,
        designation_id=designation_id,
    )
    return DesignationDeleteResponse(
        designation=_to_designation_response(result),
        message="Designation deactivated successfully",
    )

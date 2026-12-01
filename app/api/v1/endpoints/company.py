"""Company profile HTTP endpoints (GET and ADMIN-only PUT; deletion is disabled)."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_company_service
from app.core.guards import ROLE_ADMIN, get_current_principal, require_roles
from app.core.security import TokenPayload
from app.schemas.company import CompanyDetailsResponse, UpdateCompanyRequest
from app.services.company_service import (
    CompanyDetailsDTO,
    CompanyService,
    UpdateCompanyCommand,
)

router = APIRouter(prefix="/company", tags=["Company"])


def _to_company_response(dto: CompanyDetailsDTO) -> CompanyDetailsResponse:
    return CompanyDetailsResponse(
        id=dto.id,
        name=dto.name,
        email=dto.email,
        phone=dto.phone,
        address=dto.address,
        website=dto.website,
        isActive=dto.is_active,
        createdAt=dto.created_at,
        updatedAt=dto.updated_at,
    )


@router.get(
    "",
    response_model=CompanyDetailsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated user's own company details",
)
def get_company(
    principal: TokenPayload = Depends(get_current_principal),
    company_service: CompanyService = Depends(get_company_service),
) -> CompanyDetailsResponse:
    """Return details for the authenticated caller's company."""
    result = company_service.get_company(company_id=principal.company_id)
    return _to_company_response(result)


@router.put(
    "",
    response_model=CompanyDetailsResponse,
    status_code=status.HTTP_200_OK,
    summary="Update own company details (ADMIN only)",
)
def update_company(
    body: UpdateCompanyRequest,
    principal: TokenPayload = Depends(require_roles(ROLE_ADMIN)),
    company_service: CompanyService = Depends(get_company_service),
) -> CompanyDetailsResponse:
    """Update name, email, phone, address, and website for the caller's company."""
    result = company_service.update_company(
        company_id=principal.company_id,
        cmd=UpdateCompanyCommand(
            name=body.name,
            email=str(body.email) if body.email is not None else None,
            phone=body.phone,
            address=body.address,
            website=body.website,
        ),
    )
    return _to_company_response(result)

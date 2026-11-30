"""System role listing HTTP endpoint."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_user_service
from app.core.guards import ROLE_ADMIN, ROLE_HR, require_roles
from app.core.security import TokenPayload
from app.schemas.auth import RoleSummary
from app.schemas.user import RoleListResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get(
    "",
    response_model=RoleListResponse,
    status_code=status.HTTP_200_OK,
    summary="List available system roles",
)
def list_roles(
    _principal: TokenPayload = Depends(require_roles(ROLE_ADMIN, ROLE_HR)),
    user_service: UserService = Depends(get_user_service),
) -> RoleListResponse:
    """Return all seeded system roles (ADMIN or HR only)."""
    roles = user_service.list_roles()
    return RoleListResponse(
        roles=[
            RoleSummary(id=r.id, name=r.name, description=r.description)
            for r in roles
        ]
    )

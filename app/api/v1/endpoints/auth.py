"""Authentication HTTP endpoints (no business logic or DB queries)."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_auth_service
from app.core.guards import get_password_change_principal
from app.core.security import TokenPayload
from app.schemas.auth import (
    ChangePasswordRequest,
    ChangePasswordResponse,
    CompanySummary,
    LoginRequest,
    LoginResponse,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    UserSummary,
)
from app.services.auth_service import AuthService, RegisterCompanyCommand, UserDTO

router = APIRouter(prefix="/auth", tags=["Auth"])


def _to_user_summary(dto: UserDTO) -> UserSummary:
    return UserSummary(
        id=dto.id,
        employeeId=dto.employee_id,
        companyId=dto.company_id,
        username=dto.username,
        email=dto.email,
        isActive=dto.is_active,
        mustChangePassword=dto.must_change_password,
        roles=dto.roles,
    )


@router.post(
    "/register-company",
    response_model=RegisterCompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new company and initial administrator",
)
def register_company(
    body: RegisterCompanyRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> RegisterCompanyResponse:
    """Publicly register a company, initial employee, and ADMIN + EMPLOYEE user."""
    result = auth_service.register_company(
        RegisterCompanyCommand(
            company_name=body.companyName,
            company_email=str(body.companyEmail),
            first_name=body.firstName,
            last_name=body.lastName,
            email=str(body.email),
            username=body.username,
            password=body.password,
        )
    )
    assert result.company is not None
    return RegisterCompanyResponse(
        accessToken=result.access_token,
        mustChangePassword=result.must_change_password,
        user=_to_user_summary(result.user),
        company=CompanySummary(
            id=result.company.id,
            name=result.company.name,
            email=result.company.email,
            isActive=result.company.is_active,
        ),
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT token",
)
def login(
    body: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Authenticate credentials and return a normal or password-change-restricted JWT."""
    result = auth_service.login(str(body.email), body.password)
    return LoginResponse(
        accessToken=result.access_token,
        tokenScope=result.token_scope,
        mustChangePassword=result.must_change_password,
        user=_to_user_summary(result.user),
    )


@router.post(
    "/change-password",
    response_model=ChangePasswordResponse,
    status_code=status.HTTP_200_OK,
    summary="Change authenticated user's password",
)
def change_password(
    body: ChangePasswordRequest,
    principal: TokenPayload = Depends(get_password_change_principal),
    auth_service: AuthService = Depends(get_auth_service),
) -> ChangePasswordResponse:
    """Update password, clear must_change_password, and return a normal access token."""
    result = auth_service.change_password(
        user_id=principal.user_id,
        company_id=principal.company_id,
        old_password=body.oldPassword,
        new_password=body.newPassword,
    )
    return ChangePasswordResponse(
        accessToken=result.access_token,
        mustChangePassword=result.must_change_password,
        user=_to_user_summary(result.user),
    )

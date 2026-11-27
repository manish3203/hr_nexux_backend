"""Role constants and reusable authentication/RBAC guards."""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import (
    InsufficientPermissionsError,
    InvalidTokenError,
    PasswordChangeRequiredError,
)
from app.core.security import (
    TOKEN_TYPE_PASSWORD_CHANGE,
    TokenPayload,
    decode_token,
)

ROLE_ADMIN = "ADMIN"
ROLE_HR = "HR"
ROLE_MANAGER = "MANAGER"
ROLE_EMPLOYEE = "EMPLOYEE"

bearer_scheme = HTTPBearer(auto_error=False)


def _extract_payload(
    credentials: HTTPAuthorizationCredentials | None,
    settings: Settings,
) -> TokenPayload:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidTokenError()
    return decode_token(
        credentials.credentials,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def get_password_change_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> TokenPayload:
    """Authenticate either normal access or restricted password-change tokens."""
    return _extract_payload(credentials, settings)


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> TokenPayload:
    """Authenticate normal API requests and reject restricted password-change tokens."""
    payload = _extract_payload(credentials, settings)
    if payload.token_type == TOKEN_TYPE_PASSWORD_CHANGE:
        raise PasswordChangeRequiredError()
    return payload


def require_roles(*allowed_roles: str) -> Callable[[TokenPayload], TokenPayload]:
    """Return a reusable FastAPI dependency enforcing that the caller holds at least one role."""

    allowed_set = set(allowed_roles)

    def _role_guard(
        principal: TokenPayload = Depends(get_current_principal),
    ) -> TokenPayload:
        if not allowed_set.intersection(principal.roles):
            raise InsufficientPermissionsError()
        return principal

    return _role_guard

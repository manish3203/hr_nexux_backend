"""Security helpers for password hashing, password policy, temp passwords, and JWTs."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import secrets
import string

import bcrypt
import jwt

from app.core.errors import InvalidTokenError, WeakPasswordError

TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_PASSWORD_CHANGE = "password_change"

_TEMP_UPPER = string.ascii_uppercase
_TEMP_LOWER = string.ascii_lowercase
_TEMP_DIGITS = string.digits
_TEMP_ALL = _TEMP_UPPER + _TEMP_LOWER + _TEMP_DIGITS


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """Decoded JWT claims carried by authenticated requests."""

    user_id: int
    employee_id: int
    company_id: int
    roles: tuple[str, ...]
    token_type: str
    expires_at: int = 0


@dataclass(frozen=True, slots=True)
class TokenInspection:
    """Result of inspecting a JWT signature, claims, and expiration state."""

    valid: bool
    expired: bool
    reason: str | None
    payload: TokenPayload | None
    expires_at: datetime | None


def validate_password_policy(password: str) -> None:
    """Enforce minimum 8 characters containing both letters and digits."""
    if len(password) < 8:
        raise WeakPasswordError()
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        raise WeakPasswordError()


def hash_password(password: str, cost: int = 12) -> str:
    """Hash a plain-text password using bcrypt with the configured cost factor."""
    salt = bcrypt.gensalt(rounds=cost)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def generate_temporary_password(length: int = 12) -> str:
    """Generate a cryptographically random temporary password meeting policy."""
    if length < 8:
        raise ValueError("Temporary password length must be at least 8")
    chars = [
        secrets.choice(_TEMP_UPPER),
        secrets.choice(_TEMP_LOWER),
        secrets.choice(_TEMP_DIGITS),
        *[secrets.choice(_TEMP_ALL) for _ in range(length - 3)],
    ]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _encode_token(
    *,
    user_id: int,
    employee_id: int,
    company_id: int,
    roles: list[str] | tuple[str, ...],
    token_type: str,
    secret_key: str,
    algorithm: str,
    expires_minutes: int,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "userId": user_id,
        "employeeId": employee_id,
        "companyId": company_id,
        "roles": list(roles),
        "token_type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, secret_key, algorithm=algorithm)


def create_access_token(
    *,
    user_id: int,
    employee_id: int,
    company_id: int,
    roles: list[str] | tuple[str, ...],
    secret_key: str,
    algorithm: str,
    expires_minutes: int,
) -> str:
    """Create a standard API access JWT."""
    return _encode_token(
        user_id=user_id,
        employee_id=employee_id,
        company_id=company_id,
        roles=roles,
        token_type=TOKEN_TYPE_ACCESS,
        secret_key=secret_key,
        algorithm=algorithm,
        expires_minutes=expires_minutes,
    )


def create_password_change_token(
    *,
    user_id: int,
    employee_id: int,
    company_id: int,
    roles: list[str] | tuple[str, ...],
    secret_key: str,
    algorithm: str,
    expires_minutes: int,
) -> str:
    """Create a restricted JWT accepted only by /auth/change-password."""
    return _encode_token(
        user_id=user_id,
        employee_id=employee_id,
        company_id=company_id,
        roles=roles,
        token_type=TOKEN_TYPE_PASSWORD_CHANGE,
        secret_key=secret_key,
        algorithm=algorithm,
        expires_minutes=expires_minutes,
    )


def _parse_payload(raw: dict) -> TokenPayload:
    user_id = int(raw["userId"])
    employee_id = int(raw["employeeId"])
    company_id = int(raw["companyId"])
    roles = tuple(str(r) for r in raw["roles"])
    token_type = str(raw["token_type"])
    exp = int(raw["exp"])
    if token_type not in (TOKEN_TYPE_ACCESS, TOKEN_TYPE_PASSWORD_CHANGE):
        raise ValueError("Unsupported token_type")
    return TokenPayload(
        user_id=user_id,
        employee_id=employee_id,
        company_id=company_id,
        roles=roles,
        token_type=token_type,
        expires_at=exp,
    )


def decode_token(token: str, *, secret_key: str, algorithm: str) -> TokenPayload:
    """Decode and validate a JWT access or password-change token."""
    try:
        raw = jwt.decode(token, secret_key, algorithms=[algorithm])
        return _parse_payload(raw)
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise InvalidTokenError() from exc


def inspect_token(token: str, *, secret_key: str, algorithm: str) -> TokenInspection:
    """Inspect a JWT without raising on expiration, verifying signature first."""
    try:
        raw = jwt.decode(token, secret_key, algorithms=[algorithm])
        payload = _parse_payload(raw)
        return TokenInspection(
            valid=True,
            expired=False,
            reason=None,
            payload=payload,
            expires_at=datetime.fromtimestamp(payload.expires_at, tz=UTC),
        )
    except jwt.ExpiredSignatureError:
        try:
            raw = jwt.decode(
                token,
                secret_key,
                algorithms=[algorithm],
                options={"verify_exp": False},
            )
            payload = _parse_payload(raw)
            return TokenInspection(
                valid=False,
                expired=True,
                reason="TOKEN_EXPIRED",
                payload=payload,
                expires_at=datetime.fromtimestamp(payload.expires_at, tz=UTC),
            )
        except (jwt.PyJWTError, KeyError, TypeError, ValueError):
            return TokenInspection(
                valid=False,
                expired=False,
                reason="INVALID_TOKEN",
                payload=None,
                expires_at=None,
            )
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return TokenInspection(
            valid=False,
            expired=False,
            reason="INVALID_TOKEN",
            payload=None,
            expires_at=None,
        )

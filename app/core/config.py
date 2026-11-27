"""Application settings loaded and validated from environment variables."""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Configuration settings for HR Nexus Backend. Fails fast if required values are missing."""

    APP_NAME: str = "hr-nexus-backend"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Database configuration (either DATABASE_URL or all POSTGRES_* fields required)
    DATABASE_URL: str | None = None
    POSTGRES_HOST: str | None = None
    POSTGRES_PORT: int | None = Field(default=None, ge=1, le=65535)
    POSTGRES_USER: str | None = None
    POSTGRES_PASSWORD: str | None = None
    POSTGRES_DB: str | None = None
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = Field(default=5, ge=1)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0)

    # Security & JWT configuration (required; no hardcoded secret fallback)
    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = Field(...)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(..., ge=1)
    PASSWORD_CHANGE_TOKEN_EXPIRE_MINUTES: int = Field(..., ge=1)
    BCRYPT_COST: int = Field(..., ge=10, le=16)

    # Lockout policy (required)
    MAX_FAILED_LOGIN_ATTEMPTS: int = Field(..., ge=1)
    LOCKOUT_DURATION_MINUTES: int = Field(..., ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_database_configuration(self) -> "Settings":
        """Ensure either DATABASE_URL or full POSTGRES_* parameters are provided."""
        if self.DATABASE_URL:
            return self
        missing = [
            name
            for name in (
                "POSTGRES_HOST",
                "POSTGRES_PORT",
                "POSTGRES_USER",
                "POSTGRES_PASSWORD",
                "POSTGRES_DB",
            )
            if not getattr(self, name)
        ]
        if missing:
            raise ValueError(
                f"Missing database configuration. Provide DATABASE_URL or {', '.join(missing)}."
            )
        return self

    @property
    def sqlalchemy_database_url(self) -> str | URL:
        """Return DATABASE_URL or build a PostgreSQL URL from POSTGRES_* settings."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached validated Settings instance."""
    return Settings()

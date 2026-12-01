"""Application configuration (Phase 2).

Settings are loaded from environment variables and an optional local ``.env``
file using pydantic-settings. ``DATABASE_URL`` is required; a missing or invalid
value raises a clear validation error rather than failing cryptically later.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "SupplyChainIQ"
    log_level: str = "INFO"

    # Ingestion
    ingestion_batch_size: int = 5000

    # Weather integration (Open-Meteo). Disabled by default; no API key needed.
    weather_api_enabled: bool = False
    weather_api_base_url: str = "https://api.open-meteo.com"
    weather_timeout_seconds: float = 10.0
    weather_max_retries: int = 2

    # SQLAlchemy-style PostgreSQL URL, e.g.
    # postgresql+psycopg://user:password@localhost:5432/supplychainiq
    database_url: str = Field(..., description="SQLAlchemy PostgreSQL connection URL")

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        if value is None or not value.strip():
            raise ValueError("DATABASE_URL must be set and non-empty")
        if not value.startswith(("postgresql://", "postgresql+psycopg://", "postgres://")):
            raise ValueError(
                "DATABASE_URL must be a PostgreSQL URL "
                "(e.g. postgresql+psycopg://user:password@host:port/dbname)"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance."""
    return Settings()

"""Application configuration.

Settings are loaded from environment variables and an optional local ``.env``
file using pydantic-settings. ``DATABASE_URL`` is required; a missing or invalid
value raises a clear validation error rather than failing cryptically later.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator, model_validator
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

    # Monitoring (Phase 4). All time thresholds are in HOURS and evaluated
    # consistently in hours; days are derived only for display.
    monitoring_overdue_grace_hours: float = 0.0
    monitoring_overdue_high_hours: float = 48.0
    monitoring_overdue_critical_hours: float = 120.0
    monitoring_inactivity_hours: float = 24.0
    monitoring_inactivity_high_multiplier: float = 2.0

    # Delay prediction (Phase 5). Artifact paths are relative to the repo root.
    model_path: str = "ml/artifacts/delay_model.joblib"
    model_metadata_path: str = "ml/artifacts/delay_model_metadata.json"
    prediction_threshold: float = 0.5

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

    @model_validator(mode="after")
    def _validate_monitoring_thresholds(self) -> "Settings":
        if self.monitoring_overdue_grace_hours < 0:
            raise ValueError("MONITORING_OVERDUE_GRACE_HOURS must be >= 0")
        if not (
            self.monitoring_overdue_grace_hours
            < self.monitoring_overdue_high_hours
            < self.monitoring_overdue_critical_hours
        ):
            raise ValueError(
                "Monitoring overdue thresholds must satisfy "
                "grace < high < critical (all in hours)"
            )
        if self.monitoring_inactivity_hours <= 0:
            raise ValueError("MONITORING_INACTIVITY_HOURS must be > 0")
        if self.monitoring_inactivity_high_multiplier < 1:
            raise ValueError("MONITORING_INACTIVITY_HIGH_MULTIPLIER must be >= 1")
        if not 0 < self.prediction_threshold < 1:
            raise ValueError("PREDICTION_THRESHOLD must be between 0 and 1 (exclusive)")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance."""
    return Settings()

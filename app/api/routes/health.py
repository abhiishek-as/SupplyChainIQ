"""Health-check endpoints.

These endpoints intentionally expose no connection strings, credentials or
internal configuration details.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Engine, text

from app.core.config import Settings, get_settings
from app.db.session import get_engine
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Report that the API process is running."""
    return HealthResponse(status="ok", service=settings.app_name, environment=settings.app_env)


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "Database unavailable"}},
)
def health_db(engine: Engine = Depends(get_engine)) -> DatabaseHealthResponse:
    """Verify actual database connectivity with a lightweight ``SELECT 1``."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - return a safe, generic error to the client
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        )
    return DatabaseHealthResponse(status="ok", database="reachable")

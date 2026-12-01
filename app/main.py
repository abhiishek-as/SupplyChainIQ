"""FastAPI application entry point.

Run with:  uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
The control-tower frontend is served at /dashboard/.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    alerts,
    dashboard,
    events,
    health,
    orders,
    predictions,
    risk,
    shipments,
)
from app.core.config import get_settings

WEB_DIR = Path(__file__).resolve().parents[1] / "dashboards" / "web"


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="SupplyChainIQ — supply-chain disruption & risk intelligence API",
    )
    application.include_router(health.router)
    application.include_router(shipments.router)
    application.include_router(orders.router)
    application.include_router(events.router)
    application.include_router(alerts.router)
    application.include_router(risk.router)
    application.include_router(predictions.router)
    application.include_router(dashboard.router)

    if WEB_DIR.exists():
        application.mount(
            "/dashboard", StaticFiles(directory=str(WEB_DIR), html=True), name="dashboard"
        )

    @application.get("/", include_in_schema=False)
    def _root() -> RedirectResponse:
        return RedirectResponse(url="/dashboard/")

    return application


app = create_app()

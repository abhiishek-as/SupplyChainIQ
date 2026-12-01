"""FastAPI application entry point.

Run with:  uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI

from app.api.routes import alerts, events, health, orders, predictions, risk, shipments
from app.core.config import get_settings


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
    return application


app = create_app()

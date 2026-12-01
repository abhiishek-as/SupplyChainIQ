"""Dashboard aggregation endpoints (Phase 6).

Values are computed by the backend from the Phase 6 SQL reporting views so the
frontend and Power BI reconcile to the same definitions.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.dashboard import DataHealthResponse, OverviewResponse
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=OverviewResponse)
def get_overview(db: Session = Depends(get_db)) -> OverviewResponse:
    return dashboard_service.overview(db)


@router.get("/data-health", response_model=DataHealthResponse)
def get_data_health(db: Session = Depends(get_db)) -> DataHealthResponse:
    return dashboard_service.data_health(db)

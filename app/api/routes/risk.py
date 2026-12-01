"""Risk index endpoints (Phase 4).

The returned value is a deterministic **heuristic risk index (0–100)**, never a
probability; ``insufficient_data`` assessments carry a NULL score.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.models import RiskAssessment
from app.db.session import get_db
from app.schemas.common import Page
from app.schemas.risk import RiskAssessmentRead
from app.services import risk as risk_service

router = APIRouter(prefix="/api/v1", tags=["risk"])


def _risk_read(assessment: RiskAssessment) -> RiskAssessmentRead:
    factors = assessment.factors or {}
    return RiskAssessmentRead(
        id=assessment.id,
        shipment_id=assessment.shipment_id,
        score=float(assessment.score) if assessment.score is not None else None,
        category=assessment.category or risk_service.CATEGORY_INSUFFICIENT,
        method=assessment.method.value,
        model_version=assessment.model_version,
        label=factors.get("label", risk_service.RISK_LABEL),
        assessed=bool(factors.get("assessed", assessment.score is not None)),
        data_completeness=float(factors.get("data_completeness", 0.0)),
        missing_inputs=list(factors.get("missing_inputs", [])),
        factors=factors.get("factors"),
        assessed_at=assessment.assessed_at,
    )


@router.get("/risks/latest", response_model=Page[RiskAssessmentRead])
def latest_risks(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    category: Annotated[str | None, Query(max_length=50)] = None,
    min_score: Annotated[float | None, Query(ge=0, le=100)] = None,
    shipment_id: Annotated[int | None, Query(ge=1)] = None,
    db: Session = Depends(get_db),
) -> Page[RiskAssessmentRead]:
    result = risk_service.latest_assessments(
        db,
        limit=limit,
        offset=offset,
        category=category,
        min_score=min_score,
        shipment_id=shipment_id,
    )
    return Page(
        items=[_risk_read(a) for a in result.items],
        total=result.total,
        limit=limit,
        offset=offset,
    )


@router.get("/shipments/{shipment_id}/risk", response_model=RiskAssessmentRead)
def get_shipment_risk(
    shipment_id: int, db: Session = Depends(get_db)
) -> RiskAssessmentRead:
    assessment = risk_service.get_latest_for_shipment(db, shipment_id)
    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Risk assessment not found"
        )
    return _risk_read(assessment)

"""Delay-prediction endpoints (Phase 5).

Predictions are clearly labelled as model outputs, separate from observed
outcomes. If the model artifact is unavailable the endpoint returns 503; Phase 4
rule-based monitoring is unaffected.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.predictions import (
    DelayPredictionRequest,
    DelayPredictionResponse,
    ModelInfoResponse,
    ObservedOutcome,
)
from app.services import prediction as prediction_service

router = APIRouter(prefix="/api/v1", tags=["predictions"])


@router.post("/predictions/delay", response_model=DelayPredictionResponse)
def predict_delay(
    payload: DelayPredictionRequest, db: Session = Depends(get_db)
) -> DelayPredictionResponse:
    try:
        result = prediction_service.predict_shipment(db, payload.shipment_id)
    except prediction_service.PredictionShipmentNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    except prediction_service.ShipmentNotEligibleError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except prediction_service.ModelUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Delay prediction model is unavailable; rule-based monitoring is unaffected",
        )

    return DelayPredictionResponse(
        shipment_id=result.shipment_id,
        predicted_delay=result.predicted_delay,
        delay_probability=result.delay_probability,
        threshold=result.threshold,
        model_version=result.model_version,
        prediction_time=result.prediction_time,
        features_used=result.features_used,
        observed=ObservedOutcome(**result.observed) if result.observed else None,
    )


@router.get("/model/info", response_model=ModelInfoResponse)
def get_model_info() -> ModelInfoResponse:
    return ModelInfoResponse(**prediction_service.model_info())

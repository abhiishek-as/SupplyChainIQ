"""Schemas for delay-prediction endpoints (prediction vs observed separated)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DelayPredictionRequest(BaseModel):
    shipment_id: int = Field(..., ge=1)


class ObservedOutcome(BaseModel):
    delivery_status: str | None = None
    observed_is_late: int | None = None
    data_origin: str | None = None
    note: str | None = None


class DelayPredictionResponse(BaseModel):
    shipment_id: int
    label: str = "model_prediction"
    predicted_delay: bool
    delay_probability: float
    threshold: float
    model_version: str | None = None
    prediction_time: datetime
    features_used: dict
    observed: ObservedOutcome | None = None


class ModelInfoResponse(BaseModel):
    available: bool
    model_version: str | None = None
    trained_at: str | None = None
    prediction_point: str | None = None
    target: str | None = None
    features: list[str] = Field(default_factory=list)
    metrics: dict | None = None
    limitations: str | None = None

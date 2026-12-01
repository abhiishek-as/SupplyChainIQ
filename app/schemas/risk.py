"""Schemas for risk index endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class RiskAssessmentRead(BaseModel):
    id: int
    shipment_id: int | None = None
    score: float | None = None
    category: str
    method: str
    model_version: str | None = None
    label: str = "heuristic_risk_index"
    assessed: bool = True
    data_completeness: float = 0.0
    missing_inputs: list[str] = []
    factors: dict | None = None
    assessed_at: datetime

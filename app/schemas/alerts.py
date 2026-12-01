"""Schemas for alert endpoints (no customer PII)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class AlertRead(BaseModel):
    id: int
    alert_type: str
    severity: str
    status: str
    entity_type: str | None = None
    entity_id: int | None = None
    shipment_id: int | None = None
    rule_id: str | None = None
    evidence: dict | None = None
    detected_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_note: str | None = None


class AlertAction(str, Enum):
    ACKNOWLEDGE = "acknowledge"
    RESOLVE = "resolve"


class AlertUpdate(BaseModel):
    action: AlertAction
    resolution_note: str | None = Field(None, max_length=2000)

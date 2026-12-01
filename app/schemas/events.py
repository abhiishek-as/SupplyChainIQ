"""Schemas for shipment event ingestion."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator

from app.db.models.enums import EventSourceType, EventType


class ShipmentEventCreate(BaseModel):
    shipment_id: int
    event_id: str = Field(..., min_length=1, max_length=120)
    event_type: EventType
    event_time: datetime
    source_type: EventSourceType = EventSourceType.SIMULATOR
    location_name: str | None = Field(None, max_length=255)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    payload: dict | None = None

    @field_validator("event_time")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class EventIngestResponse(BaseModel):
    event_id: str
    shipment_id: int
    created: bool
    current_status: str

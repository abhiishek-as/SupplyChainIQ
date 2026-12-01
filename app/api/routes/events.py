"""Shipment event ingestion endpoint (Phase 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.events import EventIngestResponse, ShipmentEventCreate
from app.services import events as events_service

router = APIRouter(prefix="/api/v1", tags=["events"])


@router.post("/events", response_model=EventIngestResponse)
def ingest_event(
    payload: ShipmentEventCreate, db: Session = Depends(get_db)
) -> EventIngestResponse:
    try:
        result = events_service.ingest_shipment_event(
            db,
            shipment_id=payload.shipment_id,
            event_id=payload.event_id,
            event_type=payload.event_type,
            event_time=payload.event_time,
            source_type=payload.source_type,
            location_name=payload.location_name,
            latitude=payload.latitude,
            longitude=payload.longitude,
            payload=payload.payload,
        )
    except events_service.ShipmentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    db.commit()
    return EventIngestResponse(
        event_id=result.event_id,
        shipment_id=result.shipment_id,
        created=result.created,
        current_status=result.current_status.value,
    )

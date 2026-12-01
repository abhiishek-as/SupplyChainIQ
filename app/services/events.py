"""Shipment event ingestion and current-status derivation (Phase 3).

Rules (documented):
* The event history is append-only; existing events are never modified.
* A ``delivered`` event is terminal: once any delivered event exists, the
  shipment stays ``delivered`` even if an older event arrives later.
* Otherwise the current status is taken from the event with the latest
  ``event_time`` (late-arriving older events do not regress the status).
* Duplicate ``event_id`` values are safely ignored (idempotent ingestion).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Shipment, ShipmentEvent
from app.db.models.enums import EventSourceType, EventType, ShipmentStatus

EVENT_TYPE_TO_STATUS: dict[EventType, ShipmentStatus] = {
    EventType.CREATED: ShipmentStatus.CREATED,
    EventType.PICKED_UP: ShipmentStatus.PICKED_UP,
    EventType.IN_TRANSIT: ShipmentStatus.IN_TRANSIT,
    EventType.DELAY_REPORTED: ShipmentStatus.DELAY_REPORTED,
    EventType.WEATHER_RISK: ShipmentStatus.WEATHER_RISK,
    EventType.OUT_FOR_DELIVERY: ShipmentStatus.OUT_FOR_DELIVERY,
    EventType.ARRIVED_AT_WAREHOUSE: ShipmentStatus.ARRIVED_AT_WAREHOUSE,
    EventType.DELIVERED: ShipmentStatus.DELIVERED,
}


class ShipmentNotFoundError(LookupError):
    def __init__(self, shipment_id: int) -> None:
        super().__init__(f"Shipment {shipment_id} does not exist")
        self.shipment_id = shipment_id


@dataclass
class EventIngestResult:
    event_id: str
    shipment_id: int
    created: bool
    current_status: ShipmentStatus


def derive_current_status(
    events: Iterable[tuple[EventType, datetime]],
) -> ShipmentStatus:
    """Derive the current shipment status from the full event history."""
    ordered = list(events)
    if not ordered:
        return ShipmentStatus.UNKNOWN
    if any(event_type == EventType.DELIVERED for event_type, _ in ordered):
        return ShipmentStatus.DELIVERED
    latest_type, _ = max(ordered, key=lambda pair: pair[1])
    return EVENT_TYPE_TO_STATUS[latest_type]


def _recompute_status(session: Session, shipment: Shipment) -> None:
    rows = session.execute(
        select(ShipmentEvent.event_type, ShipmentEvent.event_time).where(
            ShipmentEvent.shipment_id == shipment.id
        )
    ).all()
    shipment.current_status = derive_current_status([(event_type, event_time) for event_type, event_time in rows])


def ingest_shipment_event(
    session: Session,
    *,
    shipment_id: int,
    event_id: str,
    event_type: EventType,
    event_time: datetime,
    source_type: EventSourceType,
    location_name: str | None = None,
    latitude: Decimal | float | None = None,
    longitude: Decimal | float | None = None,
    payload: dict | None = None,
) -> EventIngestResult:
    """Append a shipment event idempotently and refresh the derived status."""
    shipment = session.get(Shipment, shipment_id)
    if shipment is None:
        raise ShipmentNotFoundError(shipment_id)

    existing = session.scalar(
        select(ShipmentEvent).where(ShipmentEvent.event_id == event_id)
    )
    if existing is not None:
        return EventIngestResult(
            event_id=existing.event_id,
            shipment_id=shipment_id,
            created=False,
            current_status=shipment.current_status,
        )

    if event_time.tzinfo is None:
        event_time = event_time.replace(tzinfo=timezone.utc)

    event = ShipmentEvent(
        event_id=event_id,
        shipment_id=shipment_id,
        event_type=event_type,
        event_time=event_time,
        source_type=source_type,
        location_name=location_name,
        latitude=latitude,
        longitude=longitude,
        payload=payload,
    )
    session.add(event)
    session.flush()

    _recompute_status(session, shipment)
    session.flush()

    return EventIngestResult(
        event_id=event.event_id,
        shipment_id=shipment_id,
        created=True,
        current_status=shipment.current_status,
    )

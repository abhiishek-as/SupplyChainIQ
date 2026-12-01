"""Integration tests for the event processing service and simulator."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from app.db.models import Customer, Order, Shipment, ShipmentEvent
from app.db.models.enums import DataOrigin, EventSourceType, EventType, ShipmentStatus
from app.services.events import (
    ShipmentNotFoundError,
    ingest_shipment_event,
)
from event_simulator.run import simulate_shipment


def _make_shipment(session, source_order_id: int = 7000, key: str = "dataco:7000") -> Shipment:
    customer = Customer(source_customer_id=1)
    session.add(customer)
    session.flush()
    order = Order(
        source_order_id=source_order_id,
        customer_id=customer.id,
        order_datetime=datetime(2018, 1, 1, tzinfo=timezone.utc),
        data_origin=DataOrigin.HISTORICAL,
    )
    session.add(order)
    session.flush()
    shipment = Shipment(
        order_id=order.id,
        source_shipment_key=key,
        current_status=ShipmentStatus.UNKNOWN,
        data_origin=DataOrigin.HISTORICAL,
    )
    session.add(shipment)
    session.flush()
    return shipment


def _event_count(session, shipment_id) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(ShipmentEvent)
            .where(ShipmentEvent.shipment_id == shipment_id)
        )
        or 0
    )


def test_valid_event_is_inserted_and_status_derived(db_session):
    shipment = _make_shipment(db_session)
    result = ingest_shipment_event(
        db_session,
        shipment_id=shipment.id,
        event_id="evt-1",
        event_type=EventType.IN_TRANSIT,
        event_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
        source_type=EventSourceType.SIMULATOR,
    )
    assert result.created is True
    db_session.refresh(shipment)
    assert shipment.current_status == ShipmentStatus.IN_TRANSIT
    assert _event_count(db_session, shipment.id) == 1


def test_duplicate_event_is_ignored(db_session):
    shipment = _make_shipment(db_session)
    kwargs = dict(
        shipment_id=shipment.id,
        event_id="evt-dup",
        event_type=EventType.CREATED,
        event_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
        source_type=EventSourceType.SIMULATOR,
    )
    first = ingest_shipment_event(db_session, **kwargs)
    second = ingest_shipment_event(db_session, **kwargs)
    assert first.created is True
    assert second.created is False
    assert _event_count(db_session, shipment.id) == 1


def test_late_arriving_older_event_does_not_regress(db_session):
    shipment = _make_shipment(db_session)
    ingest_shipment_event(
        db_session, shipment_id=shipment.id, event_id="evt-late-2",
        event_type=EventType.IN_TRANSIT,
        event_time=datetime(2026, 1, 5, tzinfo=timezone.utc),
        source_type=EventSourceType.API,
    )
    ingest_shipment_event(
        db_session, shipment_id=shipment.id, event_id="evt-late-1",
        event_type=EventType.CREATED,
        event_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
        source_type=EventSourceType.API,
    )
    db_session.refresh(shipment)
    assert shipment.current_status == ShipmentStatus.IN_TRANSIT


def test_delivered_is_terminal(db_session):
    shipment = _make_shipment(db_session)
    ingest_shipment_event(
        db_session, shipment_id=shipment.id, event_id="evt-delivered",
        event_type=EventType.DELIVERED,
        event_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
        source_type=EventSourceType.API,
    )
    ingest_shipment_event(
        db_session, shipment_id=shipment.id, event_id="evt-after",
        event_type=EventType.IN_TRANSIT,
        event_time=datetime(2026, 1, 9, tzinfo=timezone.utc),
        source_type=EventSourceType.API,
    )
    db_session.refresh(shipment)
    assert shipment.current_status == ShipmentStatus.DELIVERED


def test_event_time_and_ingested_at_are_distinct(db_session):
    shipment = _make_shipment(db_session)
    event_time = datetime(2020, 5, 1, 8, 30, tzinfo=timezone.utc)
    result = ingest_shipment_event(
        db_session, shipment_id=shipment.id, event_id="evt-times",
        event_type=EventType.CREATED, event_time=event_time,
        source_type=EventSourceType.SIMULATOR,
    )
    event = db_session.scalar(
        select(ShipmentEvent).where(ShipmentEvent.event_id == result.event_id)
    )
    db_session.refresh(event)
    assert event.event_time == event_time
    assert event.ingested_at is not None
    assert event.ingested_at.year > event.event_time.year


def test_nonexistent_shipment_is_rejected(db_session):
    with pytest.raises(ShipmentNotFoundError):
        ingest_shipment_event(
            db_session, shipment_id=999999, event_id="evt-missing",
            event_type=EventType.CREATED,
            event_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            source_type=EventSourceType.SIMULATOR,
        )


def test_simulator_events_are_labelled_and_idempotent(db_session):
    shipment = _make_shipment(db_session)
    created_first = simulate_shipment(db_session, shipment, seed=42)
    created_second = simulate_shipment(db_session, shipment, seed=42)

    assert created_first > 0
    assert created_second == 0  # deterministic ids -> no duplicates

    events = list(
        db_session.scalars(
            select(ShipmentEvent).where(ShipmentEvent.shipment_id == shipment.id)
        ).all()
    )
    assert len(events) == created_first
    assert all(e.source_type == EventSourceType.SIMULATOR for e in events)
    assert all(e.payload and e.payload.get("simulated") is True for e in events)
    db_session.refresh(shipment)
    assert shipment.current_status == ShipmentStatus.DELIVERED

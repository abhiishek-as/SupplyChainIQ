"""Integration tests for the simulated-fixture seed script."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.db.models import Shipment, ShipmentEvent
from app.db.models.enums import DataOrigin, EventSourceType
from scripts.seed_simulated_shipments import seed_simulated_shipments
from tests.integration._support import make_shipment

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def test_seed_creates_labelled_simulated_shipment(db_session):
    ids = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="overdue", count=1, prefix="seedA"
    )
    shipment = db_session.get(Shipment, ids[0])
    assert shipment is not None
    assert shipment.data_origin == DataOrigin.SIMULATED
    assert shipment.source_system == "simulator"
    assert shipment.expected_delivery_at < NOW
    events = db_session.scalars(
        select(ShipmentEvent).where(ShipmentEvent.shipment_id == shipment.id)
    ).all()
    assert events
    assert all(e.source_type == EventSourceType.SIMULATOR for e in events)
    assert all(e.payload and e.payload.get("simulated") is True for e in events)


def test_seed_is_idempotent(db_session):
    first = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="overdue", count=1, prefix="seedB"
    )
    second = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="overdue", count=1, prefix="seedB"
    )
    assert first == second
    count = db_session.scalar(
        select(func.count()).select_from(Shipment).where(
            Shipment.source_shipment_key == "seedB:0"
        )
    )
    assert count == 1


def test_seed_does_not_touch_historical(db_session):
    historical = make_shipment(
        db_session, "seed-historical", data_origin=DataOrigin.HISTORICAL,
        expected_delivery_at=NOW - timedelta(days=2000),
    )
    before = historical.expected_delivery_at

    seed_simulated_shipments(db_session, as_of=NOW, scenario="overdue", prefix="seedC")

    db_session.refresh(historical)
    assert historical.expected_delivery_at == before
    assert historical.data_origin == DataOrigin.HISTORICAL


def test_scenario_schedules(db_session):
    on_time = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="on_time", prefix="seedD"
    )[0]
    critical = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="overdue_critical", prefix="seedE"
    )[0]
    inactive = seed_simulated_shipments(
        db_session, as_of=NOW, scenario="inactive", prefix="seedF"
    )[0]

    assert db_session.get(Shipment, on_time).expected_delivery_at > NOW
    assert db_session.get(Shipment, critical).expected_delivery_at < NOW - timedelta(days=5)
    inactive_events = db_session.scalars(
        select(ShipmentEvent).where(ShipmentEvent.shipment_id == inactive)
    ).all()
    assert all(e.ingested_at <= NOW - timedelta(hours=30) for e in inactive_events)

"""Integration tests for the database schema and ORM models.

These tests require a running PostgreSQL (started via Docker Compose) and run
against the isolated ``supplychainiq_test`` database configured in conftest.py.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    Customer,
    Order,
    OrderItem,
    Shipment,
    ShipmentEvent,
)
from app.db.models.enums import DataOrigin, EventSourceType, EventType, ShipmentStatus


def _create_shipment_chain(session, order_source_id: int = 1000, shipment_key: str = "dataco:1000"):
    customer = Customer(source_customer_id=order_source_id)
    session.add(customer)
    session.flush()

    order = Order(
        source_order_id=order_source_id,
        customer_id=customer.id,
        order_datetime=datetime(2020, 1, 1, tzinfo=timezone.utc),
        data_origin=DataOrigin.HISTORICAL,
    )
    session.add(order)
    session.flush()

    shipment = Shipment(
        order_id=order.id,
        source_shipment_key=shipment_key,
        current_status=ShipmentStatus.CREATED,
        data_origin=DataOrigin.HISTORICAL,
    )
    session.add(shipment)
    session.flush()
    return customer, order, shipment


def test_all_tables_created(engine):
    tables = set(inspect(engine).get_table_names())
    expected = {
        "customers",
        "products",
        "orders",
        "order_items",
        "shipments",
        "shipment_events",
        "suppliers",
        "warehouses",
        "inventory_records",
        "risk_assessments",
        "alerts",
        "alembic_version",
    }
    assert expected <= tables


def test_primary_key_autoincrement(db_session):
    customer = Customer(source_customer_id=42)
    db_session.add(customer)
    db_session.flush()
    assert customer.id is not None
    assert customer.id > 0


def test_unique_constraint_rejects_duplicate_source_id(db_session):
    db_session.add(Customer(source_customer_id=555))
    db_session.flush()
    with pytest.raises(IntegrityError):
        db_session.add(Customer(source_customer_id=555))
        db_session.flush()
    db_session.rollback()


def test_foreign_key_rejects_orphan_order_item(db_session):
    orphan = OrderItem(order_id=999_999, source_order_item_id=1)
    db_session.add(orphan)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_shipment_event_references_valid_shipment(db_session):
    _, _, shipment = _create_shipment_chain(db_session)
    event = ShipmentEvent(
        event_id="evt-valid-1",
        shipment_id=shipment.id,
        event_type=EventType.IN_TRANSIT,
        event_time=datetime(2020, 1, 2, tzinfo=timezone.utc),
        source_type=EventSourceType.SIMULATOR,
    )
    db_session.add(event)
    db_session.flush()
    assert event.id is not None
    assert event.shipment_id == shipment.id


def test_shipment_event_rejects_invalid_shipment(db_session):
    event = ShipmentEvent(
        event_id="evt-orphan-1",
        shipment_id=888_888,
        event_type=EventType.CREATED,
        event_time=datetime(2020, 1, 2, tzinfo=timezone.utc),
        source_type=EventSourceType.SIMULATOR,
    )
    db_session.add(event)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_duplicate_event_id_rejected(db_session):
    _, _, shipment = _create_shipment_chain(db_session)
    db_session.add(
        ShipmentEvent(
            event_id="evt-duplicate",
            shipment_id=shipment.id,
            event_type=EventType.CREATED,
            event_time=datetime(2020, 1, 2, tzinfo=timezone.utc),
            source_type=EventSourceType.SIMULATOR,
        )
    )
    db_session.flush()
    with pytest.raises(IntegrityError):
        db_session.add(
            ShipmentEvent(
                event_id="evt-duplicate",
                shipment_id=shipment.id,
                event_type=EventType.IN_TRANSIT,
                event_time=datetime(2020, 1, 3, tzinfo=timezone.utc),
                source_type=EventSourceType.SIMULATOR,
            )
        )
        db_session.flush()
    db_session.rollback()


def test_event_time_and_ingestion_time_are_separate(db_session):
    _, _, shipment = _create_shipment_chain(db_session)
    event_time = datetime(2020, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    event = ShipmentEvent(
        event_id="evt-time-1",
        shipment_id=shipment.id,
        event_type=EventType.CREATED,
        event_time=event_time,
        source_type=EventSourceType.HISTORICAL,
    )
    db_session.add(event)
    db_session.flush()
    db_session.refresh(event)

    assert event.event_time == event_time
    assert event.ingested_at is not None
    # Ingested now (2026), event occurred in 2020 -> clearly distinct.
    assert event.ingested_at.year > event.event_time.year


def test_duplicate_shipment_source_key_rejected(db_session):
    _create_shipment_chain(db_session, order_source_id=2000, shipment_key="dataco:2000")
    _, order2, _ = _create_shipment_chain(db_session, order_source_id=2001, shipment_key="dataco:2001")
    with pytest.raises(IntegrityError):
        db_session.add(
            Shipment(
                order_id=order2.id,
                source_shipment_key="dataco:2001",
                data_origin=DataOrigin.HISTORICAL,
            )
        )
        db_session.flush()
    db_session.rollback()

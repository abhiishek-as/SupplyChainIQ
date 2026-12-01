"""Unit tests for shipment status derivation (no database)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.db.models.enums import EventType, ShipmentStatus
from app.services.events import EVENT_TYPE_TO_STATUS, derive_current_status

T1 = datetime(2026, 1, 1, tzinfo=timezone.utc)
T2 = datetime(2026, 1, 2, tzinfo=timezone.utc)
T3 = datetime(2026, 1, 3, tzinfo=timezone.utc)


def test_empty_history_is_unknown():
    assert derive_current_status([]) == ShipmentStatus.UNKNOWN


def test_latest_event_wins():
    status = derive_current_status(
        [(EventType.CREATED, T1), (EventType.IN_TRANSIT, T2)]
    )
    assert status == ShipmentStatus.IN_TRANSIT


def test_late_arriving_older_event_does_not_regress():
    # In-transit at T2 arrives first conceptually; a CREATED at T1 arrives later.
    status = derive_current_status(
        [(EventType.IN_TRANSIT, T2), (EventType.CREATED, T1)]
    )
    assert status == ShipmentStatus.IN_TRANSIT


def test_delivered_is_terminal():
    status = derive_current_status(
        [(EventType.DELIVERED, T1), (EventType.IN_TRANSIT, T3)]
    )
    assert status == ShipmentStatus.DELIVERED


def test_all_event_types_have_status_mapping():
    for event_type in EventType:
        assert event_type in EVENT_TYPE_TO_STATUS

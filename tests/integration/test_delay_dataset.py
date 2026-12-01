"""Integration tests for building the delay-training frame from the database."""

from __future__ import annotations

from app.db.models.enums import DataOrigin, ShipmentStatus
from ml.features.delay import (
    FEATURE_COLUMNS,
    LEAKAGE_COLUMNS,
    TARGET_COLUMN,
    build_training_frame,
)
from tests.integration._support import make_shipment


def _historical(session, key, delivery_status, actual_days, scheduled_days=3):
    shipment = make_shipment(
        session,
        key,
        data_origin=DataOrigin.HISTORICAL,
        status=ShipmentStatus.DELIVERED,
        scheduled_days=scheduled_days,
    )
    shipment.delivery_status = delivery_status
    shipment.actual_days = actual_days
    session.flush()
    return shipment


def test_build_training_frame_target_and_exclusions(db_session):
    late = _historical(db_session, "ml-late", "Late delivery", actual_days=5)
    on_time = _historical(db_session, "ml-ontime", "Shipping on time", actual_days=2)
    advance = _historical(db_session, "ml-advance", "Advance shipping", actual_days=1)
    canceled = _historical(db_session, "ml-canceled", "Shipping canceled", actual_days=4)
    canceled.current_status = ShipmentStatus.CANCELED
    db_session.flush()

    frame = build_training_frame(db_session)

    ids = set(frame["shipment_id"])
    assert {late.id, on_time.id, advance.id} <= ids
    assert canceled.id not in ids  # canceled shipments excluded

    target_by_id = dict(zip(frame["shipment_id"], frame[TARGET_COLUMN]))
    assert target_by_id[late.id] == 1
    assert target_by_id[on_time.id] == 0
    assert target_by_id[advance.id] == 0

    for column in FEATURE_COLUMNS:
        assert column in frame.columns
    assert LEAKAGE_COLUMNS.isdisjoint(frame.columns)
    assert "order_datetime" in frame.columns

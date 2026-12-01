"""Unit tests for the delay-prediction feature contract and leakage guards."""

from __future__ import annotations

from datetime import datetime, timezone

from ml.features.delay import (
    FEATURE_COLUMNS,
    LEAKAGE_COLUMNS,
    NUMERIC_FEATURES,
    feature_frame,
    feature_row,
    target_from_delivery_status,
)


def test_target_from_delivery_status():
    assert target_from_delivery_status("Late delivery") == 1
    assert target_from_delivery_status("Shipping on time") == 0
    assert target_from_delivery_status("Advance shipping") == 0
    assert target_from_delivery_status("Shipping canceled") is None
    assert target_from_delivery_status(None) is None


def test_leakage_columns_are_never_features():
    assert LEAKAGE_COLUMNS.isdisjoint(FEATURE_COLUMNS)
    for forbidden in (
        "delivery_status",
        "actual_days",
        "actual_delivery_at",
        "late_delivery_risk",
        "current_status",
        "expected_delivery_at",
        "order_status",
    ):
        assert forbidden in LEAKAGE_COLUMNS


def test_feature_row_time_parts():
    row = feature_row(
        scheduled_days=4,
        order_datetime=datetime(2021, 5, 4, 13, 0, tzinfo=timezone.utc),
        order_item_count=2,
        total_quantity=3,
        order_value=600.0,
        shipping_mode="Standard Class",
        market="Europe",
        order_region="Western Europe",
        order_country="France",
        product_category="Fishing",
        customer_segment="Consumer",
        payment_type="DEBIT",
    )
    assert row["order_month"] == 5
    assert row["order_weekday"] == 1  # Tuesday
    assert row["order_hour"] == 13
    assert row["order_quarter"] == 2
    assert set(FEATURE_COLUMNS) == set(row)


def test_feature_frame_enforces_column_contract():
    row = feature_row(
        scheduled_days=3,
        order_datetime=datetime(2020, 1, 1, tzinfo=timezone.utc),
        order_item_count=1,
        total_quantity=1,
        order_value=10.0,
        shipping_mode=None,
        market=None,
        order_region=None,
        order_country=None,
        product_category=None,
        customer_segment=None,
        payment_type=None,
    )
    frame = feature_frame([row])
    assert list(frame.columns) == FEATURE_COLUMNS
    assert all(column in frame.columns for column in NUMERIC_FEATURES)

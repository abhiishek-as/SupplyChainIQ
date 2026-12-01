"""Unit tests for DataCo record transformation (no database)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.db.models.enums import ShipmentStatus
from pipelines.ingestion.schema import MAPPED_COLUMNS, PII_COLUMNS
from pipelines.ingestion.transform import (
    RowValidationError,
    map_current_status,
    parse_timestamp,
    transform_record,
)


def base_record(**overrides):
    record = {
        "Order Id": "77202",
        "Order Item Id": "180517",
        "order date (DateOrders)": "2018-01-31 22:56",
        "Customer Id": "20755",
        "Customer Segment": "Consumer",
        "Customer City": "Caguas",
        "Customer State": "PR",
        "Customer Country": "Puerto Rico",
        "Product Card Id": "1360",
        "Product Name": "Smart watch",
        "Category Id": "73",
        "Category Name": "Sporting Goods",
        "Product Price": "327.75",
        "Product Image": "http://images.example/smart-watch",
        "Order Status": "COMPLETE",
        "Type": "DEBIT",
        "Shipping Mode": "Standard Class",
        "Market": "Pacific Asia",
        "Order Region": "Southeast Asia",
        "Order Country": "Indonesia",
        "Order State": "Java",
        "Order City": "Bekasi",
        "Order Item Quantity": "1",
        "Order Item Product Price": "327.75",
        "Order Item Discount": "13.11",
        "Order Item Discount Rate": "0.04",
        "Order Item Profit Ratio": "0.29",
        "Order Item Total": "314.64",
        "Sales": "327.75",
        "Days for shipment (scheduled)": "4",
        "Days for shipping (real)": "3",
        "shipping date (DateOrders)": "2018-02-03 22:56",
        "Delivery Status": "Advance shipping",
    }
    record.update(overrides)
    return record


def test_transform_maps_core_entities():
    row = transform_record(base_record())
    assert row.customer["source_customer_id"] == 20755
    assert row.product["source_product_id"] == 1360
    assert row.order["source_order_id"] == 77202
    assert row.order_item["source_order_item_id"] == 180517
    assert row.shipment["source_shipment_key"] == "dataco:77202"
    assert row.order_item["quantity"] == 1
    assert row.order_item["unit_price"] == Decimal("327.75")


def test_transform_parses_dates_as_utc():
    row = transform_record(base_record())
    assert row.order["order_datetime"] == datetime(2018, 1, 31, 22, 56, tzinfo=timezone.utc)
    assert row.shipment["shipped_at"] == datetime(2018, 2, 3, 22, 56, tzinfo=timezone.utc)


def test_expected_delivery_is_derived_from_scheduled_days():
    row = transform_record(base_record())
    assert row.shipment["expected_delivery_at"] == datetime(
        2018, 2, 4, 22, 56, tzinfo=timezone.utc
    )


def test_delivery_status_maps_to_current_status():
    assert map_current_status("Late delivery") == ShipmentStatus.DELIVERED
    assert map_current_status("Shipping canceled") == ShipmentStatus.CANCELED
    assert map_current_status(None) == ShipmentStatus.UNKNOWN


def test_pii_columns_are_not_mapped_or_transformed():
    assert PII_COLUMNS.isdisjoint(MAPPED_COLUMNS)
    row = transform_record(
        base_record(**{"Customer Email": "a@b.com", "Customer Password": "secret"})
    )
    assert set(row.customer.keys()) == {
        "source_system",
        "source_customer_id",
        "segment",
        "city",
        "state",
        "country",
    }


def test_invalid_order_date_raises():
    with pytest.raises(RowValidationError):
        transform_record(base_record(**{"order date (DateOrders)": "not-a-date"}))


def test_missing_order_id_raises():
    with pytest.raises(RowValidationError):
        transform_record(base_record(**{"Order Id": ""}))


def test_invalid_numbers_become_none():
    row = transform_record(base_record(**{"Order Item Quantity": "abc"}))
    assert row.order_item["quantity"] is None


def test_empty_shipping_date_becomes_none():
    row = transform_record(base_record(**{"shipping date (DateOrders)": ""}))
    assert row.shipment["shipped_at"] is None


def test_parse_timestamp_returns_none_for_invalid():
    assert parse_timestamp("") is None
    assert parse_timestamp("nonsense") is None

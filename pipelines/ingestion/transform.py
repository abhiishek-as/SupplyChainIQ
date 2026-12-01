"""Pure transformation helpers for DataCo records.

Keeping transformation pure (no database access) makes validation and cleaning
straightforward to unit test. Each CSV record becomes a :class:`TransformedRow`
containing dictionaries for the five target entities.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

import pandas as pd

from app.db.models.enums import DataOrigin, ShipmentStatus
from pipelines.ingestion.schema import (
    DELIVERY_STATUS_TO_CURRENT,
    SOURCE_SYSTEM,
)


class RowValidationError(ValueError):
    """Raised when a source record cannot be safely transformed."""


@dataclass
class TransformedRow:
    customer: dict[str, Any] | None
    product: dict[str, Any] | None
    order: dict[str, Any] = field(default_factory=dict)
    order_item: dict[str, Any] = field(default_factory=dict)
    shipment: dict[str, Any] = field(default_factory=dict)


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def clean_str(value: Any, max_length: int | None = None) -> str | None:
    if _is_missing(value):
        return None
    text = str(value).strip()
    if text == "":
        return None
    if max_length is not None:
        text = text[:max_length]
    return text


def to_int(value: Any) -> int | None:
    if _is_missing(value) or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def to_decimal(value: Any) -> Decimal | None:
    if _is_missing(value) or value == "":
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def parse_timestamp(value: Any) -> datetime | None:
    """Parse a DataCo date string into a UTC-aware datetime (or None)."""
    if _is_missing(value) or value == "":
        return None
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    timestamp = pd.Timestamp(parsed)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return timestamp.to_pydatetime()


def map_current_status(delivery_status: str | None) -> ShipmentStatus:
    if delivery_status is None:
        return ShipmentStatus.UNKNOWN
    return ShipmentStatus(
        DELIVERY_STATUS_TO_CURRENT.get(delivery_status, ShipmentStatus.UNKNOWN.value)
    )


def transform_record(record: Mapping[str, Any]) -> TransformedRow:
    """Transform one raw DataCo record; raise RowValidationError if invalid."""
    order_source_id = to_int(record.get("Order Id"))
    if order_source_id is None:
        raise RowValidationError("missing/invalid Order Id")

    item_source_id = to_int(record.get("Order Item Id"))
    if item_source_id is None:
        raise RowValidationError("missing/invalid Order Item Id")

    order_datetime = parse_timestamp(record.get("order date (DateOrders)"))
    if order_datetime is None:
        raise RowValidationError("missing/invalid order date")

    customer_source_id = to_int(record.get("Customer Id"))
    customer = None
    if customer_source_id is not None:
        customer = {
            "source_system": SOURCE_SYSTEM,
            "source_customer_id": customer_source_id,
            "segment": clean_str(record.get("Customer Segment"), 50),
            "city": clean_str(record.get("Customer City"), 255),
            "state": clean_str(record.get("Customer State"), 255),
            "country": clean_str(record.get("Customer Country"), 100),
        }

    product = None
    product_source_id = to_int(record.get("Product Card Id"))
    if product_source_id is not None:
        product = {
            "source_system": SOURCE_SYSTEM,
            "source_product_id": product_source_id,
            "name": clean_str(record.get("Product Name"), 255),
            "category_source_id": to_int(record.get("Category Id")),
            "category_name": clean_str(record.get("Category Name"), 255),
            "price": to_decimal(record.get("Product Price")),
            "image_url": clean_str(record.get("Product Image"), 500),
        }

    order = {
        "source_system": SOURCE_SYSTEM,
        "source_order_id": order_source_id,
        "customer_source_id": customer_source_id,
        "order_datetime": order_datetime,
        "order_status": clean_str(record.get("Order Status"), 40),
        "payment_type": clean_str(record.get("Type"), 40),
        "shipping_mode": clean_str(record.get("Shipping Mode"), 60),
        "market": clean_str(record.get("Market"), 60),
        "order_region": clean_str(record.get("Order Region"), 120),
        "order_country": clean_str(record.get("Order Country"), 120),
        "order_state": clean_str(record.get("Order State"), 120),
        "order_city": clean_str(record.get("Order City"), 255),
        "data_origin": DataOrigin.HISTORICAL,
    }

    order_item = {
        "source_system": SOURCE_SYSTEM,
        "source_order_item_id": item_source_id,
        "order_source_id": order_source_id,
        "product_source_id": product_source_id,
        "quantity": to_int(record.get("Order Item Quantity")),
        "unit_price": to_decimal(record.get("Order Item Product Price")),
        "discount": to_decimal(record.get("Order Item Discount")),
        "discount_rate": to_decimal(record.get("Order Item Discount Rate")),
        "profit_ratio": to_decimal(record.get("Order Item Profit Ratio")),
        "item_total": to_decimal(record.get("Order Item Total")),
        "sales": to_decimal(record.get("Sales")),
    }

    delivery_status = clean_str(record.get("Delivery Status"), 40)
    scheduled_days = to_int(record.get("Days for shipment (scheduled)"))
    shipped_at = parse_timestamp(record.get("shipping date (DateOrders)"))
    expected_delivery_at = (
        order_datetime + timedelta(days=scheduled_days)
        if scheduled_days is not None
        else None
    )
    shipment = {
        "source_system": SOURCE_SYSTEM,
        "source_shipment_key": f"{SOURCE_SYSTEM}:{order_source_id}",
        "order_source_id": order_source_id,
        "shipping_mode": clean_str(record.get("Shipping Mode"), 60),
        "scheduled_days": scheduled_days,
        "actual_days": to_int(record.get("Days for shipping (real)")),
        "shipped_at": shipped_at,
        "expected_delivery_at": expected_delivery_at,
        "delivery_status": delivery_status,
        "current_status": map_current_status(delivery_status),
        "data_origin": DataOrigin.HISTORICAL,
    }

    return TransformedRow(
        customer=customer,
        product=product,
        order=order,
        order_item=order_item,
        shipment=shipment,
    )


def row_timestamp_now() -> datetime:
    """UTC now helper (kept here for deterministic testing seams)."""
    return datetime.now(timezone.utc)

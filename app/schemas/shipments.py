"""Schemas for shipment and order endpoints (no customer PII)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class OrderSummary(BaseModel):
    order_id: int
    source_order_id: int
    order_status: str | None = None
    market: str | None = None
    order_country: str | None = None
    order_region: str | None = None


class ShipmentSummary(BaseModel):
    id: int
    order_id: int
    source_order_id: int
    shipping_mode: str | None = None
    current_status: str
    delivery_status: str | None = None
    shipped_at: datetime | None = None
    expected_delivery_at: datetime | None = None
    order_country: str | None = None
    order_region: str | None = None
    data_origin: str


class ShipmentDetail(ShipmentSummary):
    scheduled_days: int | None = None
    actual_days: int | None = None
    actual_delivery_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    order: OrderSummary


class ShipmentEventRead(BaseModel):
    id: int
    event_id: str
    event_type: str
    event_time: datetime
    ingested_at: datetime
    source_type: str
    location_name: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class OrderItemRead(BaseModel):
    id: int
    source_order_item_id: int
    product_id: int | None = None
    quantity: int | None = None
    unit_price: Decimal | None = None
    item_total: Decimal | None = None
    sales: Decimal | None = None


class OrderDetail(BaseModel):
    id: int
    source_order_id: int
    order_datetime: datetime
    order_status: str | None = None
    payment_type: str | None = None
    shipping_mode: str | None = None
    market: str | None = None
    order_country: str | None = None
    order_region: str | None = None
    data_origin: str
    items: list[OrderItemRead]
    shipment_ids: list[int]

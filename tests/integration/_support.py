"""Shared helpers for integration tests (not collected by pytest)."""

from __future__ import annotations

import itertools
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy import select

from app.db.models import (
    Customer,
    Order,
    OrderItem,
    Product,
    Shipment,
    ShipmentEvent,
)
from app.db.models.enums import DataOrigin, EventSourceType, EventType, ShipmentStatus

BASE_ROW = {
    "Order Id": "1001",
    "Order Item Id": "1",
    "order date (DateOrders)": "2018-01-31 22:56",
    "Customer Id": "5001",
    "Customer Segment": "Consumer",
    "Customer City": "Caguas",
    "Customer State": "PR",
    "Customer Country": "Puerto Rico",
    "Product Card Id": "9001",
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
    "Order Item Discount": "0",
    "Order Item Discount Rate": "0",
    "Order Item Profit Ratio": "0.29",
    "Order Item Total": "327.75",
    "Sales": "327.75",
    "Days for shipment (scheduled)": "4",
    "Days for shipping (real)": "3",
    "shipping date (DateOrders)": "2018-02-03 22:56",
    "Delivery Status": "Advance shipping",
}


def make_row(order_id, item_id, **overrides) -> dict[str, str]:
    row = dict(BASE_ROW)
    row["Order Id"] = str(order_id)
    row["Order Item Id"] = str(item_id)
    for key, value in overrides.items():
        row[key] = str(value)
    return row


def write_csv(path: Path, rows: list[dict], encoding: str = "utf-8") -> Path:
    pd.DataFrame(rows).to_csv(path, index=False, encoding=encoding)
    return path


def seed_shipment_data(session_factory) -> dict:
    """Insert committed sample orders/shipments for API tests."""
    from app.db.models import Customer, Order, OrderItem, Product, Shipment
    from app.db.models.enums import DataOrigin, ShipmentStatus

    dt = datetime(2018, 1, 31, 22, 56, tzinfo=timezone.utc)
    plan = [
        (ShipmentStatus.DELIVERED, "Late delivery"),
        (ShipmentStatus.IN_TRANSIT, "Advance shipping"),
        (ShipmentStatus.DELIVERED, "Shipping on time"),
    ]
    order_ids: list[int] = []
    shipment_ids: list[int] = []
    with session_factory() as session:
        customer = Customer(
            source_customer_id=5001, segment="Consumer", city="Caguas",
            state="PR", country="Puerto Rico",
        )
        product = Product(
            source_product_id=9001, name="Smart watch",
            category_source_id=73, category_name="Sporting Goods",
            price=Decimal("327.75"),
        )
        session.add_all([customer, product])
        session.flush()
        for index, (current_status, delivery_status) in enumerate(plan):
            order = Order(
                source_order_id=100 + index,
                customer_id=customer.id,
                order_datetime=dt,
                order_status="COMPLETE",
                payment_type="DEBIT",
                shipping_mode="Standard Class",
                market="LATAM",
                order_region="South America",
                order_country="Brazil",
                order_state="SP",
                order_city="Sao Paulo",
                data_origin=DataOrigin.HISTORICAL,
            )
            session.add(order)
            session.flush()
            for line in range(2):
                session.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        source_order_item_id=10000 + index * 10 + line,
                        quantity=1,
                        unit_price=Decimal("327.75"),
                        item_total=Decimal("327.75"),
                        sales=Decimal("327.75"),
                    )
                )
            shipment = Shipment(
                order_id=order.id,
                source_shipment_key=f"dataco:{100 + index}",
                shipping_mode="Standard Class",
                scheduled_days=4,
                actual_days=3 + index,
                shipped_at=dt,
                expected_delivery_at=dt,
                delivery_status=delivery_status,
                current_status=current_status,
                data_origin=DataOrigin.HISTORICAL,
            )
            session.add(shipment)
            session.flush()
            order_ids.append(order.id)
            shipment_ids.append(shipment.id)
        session.commit()
    return {"order_ids": order_ids, "shipment_ids": shipment_ids}


# --- Phase 4 helpers -------------------------------------------------------

_SOURCE_SEQ = itertools.count(1)


def ensure_simulated_customer_product(session):
    customer = session.scalar(
        select(Customer).where(
            Customer.source_system == "simulator", Customer.source_customer_id == 1
        )
    )
    if customer is None:
        customer = Customer(
            source_system="simulator", source_customer_id=1, segment="Simulated"
        )
        session.add(customer)
        session.flush()
    product = session.scalar(
        select(Product).where(
            Product.source_system == "simulator", Product.source_product_id == 1
        )
    )
    if product is None:
        product = Product(
            source_system="simulator", source_product_id=1, name="Simulated Product",
            price=Decimal("600.00"),
        )
        session.add(product)
        session.flush()
    return customer, product


def make_shipment(
    session,
    key: str,
    *,
    data_origin: DataOrigin = DataOrigin.SIMULATED,
    status: ShipmentStatus = ShipmentStatus.IN_TRANSIT,
    expected_delivery_at: datetime | None = None,
    scheduled_days: int | None = 3,
    shipping_mode: str | None = "Standard Class",
    order_value: Decimal | None = Decimal("600.00"),
    events: list[tuple[EventType, datetime, datetime]] | None = None,
    order_datetime: datetime | None = None,
) -> Shipment:
    """Create a shipment (plus order/item/customer) with explicit events."""
    customer, product = ensure_simulated_customer_product(session)
    sequence = next(_SOURCE_SEQ)
    order = Order(
        source_system="simulator",
        source_order_id=3_000_000 + sequence,
        customer_id=customer.id,
        order_datetime=order_datetime or datetime(2026, 1, 1, tzinfo=timezone.utc),
        order_status="PROCESSING",
        shipping_mode=shipping_mode,
        data_origin=data_origin,
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            product_id=product.id,
            source_system="simulator",
            source_order_item_id=4_000_000 + sequence,
            quantity=1,
            unit_price=order_value,
            item_total=order_value,
            sales=order_value,
        )
    )
    shipment = Shipment(
        order_id=order.id,
        source_system="simulator",
        source_shipment_key=key,
        shipping_mode=shipping_mode,
        scheduled_days=scheduled_days,
        shipped_at=order_datetime,
        expected_delivery_at=expected_delivery_at,
        current_status=status,
        data_origin=data_origin,
    )
    session.add(shipment)
    session.flush()
    for index, (event_type, event_time, ingested_at) in enumerate(events or []):
        session.add(
            ShipmentEvent(
                event_id=f"{key}:{event_type.value}:{index}",
                shipment_id=shipment.id,
                event_type=event_type,
                event_time=event_time,
                ingested_at=ingested_at,
                source_type=EventSourceType.SIMULATOR,
                payload={"simulated": True},
            )
        )
    session.flush()
    return shipment

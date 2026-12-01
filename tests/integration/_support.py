"""Shared helpers for integration tests (not collected by pytest)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd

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

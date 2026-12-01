"""Delay-prediction feature contract and training-frame builder (Phase 5).

Prediction question
-------------------
"At the time an order is placed, what is the probability that its shipment will
be delivered later than scheduled?"

Prediction point: **order placement**. Only information available at that moment
is used (order attributes, scheduled duration, product/customer categories and
order date parts). No in-transit events, actual durations, or final statuses are
used as features.

Target
------
``is_late = 1`` when the final ``Delivery Status`` is ``Late delivery`` (which the
Phase 1 audit verified is exactly ``actual_days > scheduled_days``), ``0`` for
``Shipping on time`` / ``Advance shipping``. Canceled shipments have no delivery
outcome and are excluded from training and evaluation.

Leakage
-------
The following are post-outcome / prediction-time-unavailable and are never
features: ``delivery_status``, ``actual_days``, ``actual_delivery_at``,
``late_delivery_risk`` (the DataCo label), ``current_status``,
``expected_delivery_at``, ``shipping date``, and final ``order_status``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Customer, Order, OrderItem, Product, Shipment
from app.db.models.enums import DataOrigin

MODEL_VERSION = "delay-model-v1"
PREDICTION_POINT = "order_placement"
TARGET_COLUMN = "is_late"

VALID_DELIVERY_STATUSES = ("Late delivery", "Advance shipping", "Shipping on time")
CANCELED_DELIVERY_STATUS = "Shipping canceled"

TARGET_DEFINITION = (
    "is_late = 1 when final Delivery Status == 'Late delivery' "
    "(equivalently actual_days > scheduled_days); 0 for 'Shipping on time'/"
    "'Advance shipping'. Canceled shipments are excluded."
)

# Numeric features available at order placement.
NUMERIC_FEATURES = [
    "scheduled_days",
    "order_item_count",
    "total_quantity",
    "order_value",
    "order_month",
    "order_weekday",
    "order_hour",
    "order_quarter",
]

# Categorical features available at order placement.
CATEGORICAL_FEATURES = [
    "shipping_mode",
    "market",
    "order_region",
    "order_country",
    "product_category",
    "customer_segment",
    "payment_type",
]

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Never used as features (post-outcome or unavailable at prediction time).
LEAKAGE_COLUMNS = {
    "delivery_status",
    "actual_days",
    "actual_delivery_at",
    "late_delivery_risk",
    "Late_delivery_risk",
    "current_status",
    "expected_delivery_at",
    "shipping_date",
    "shipping date (DateOrders)",
    "order_status",
}


def target_from_delivery_status(delivery_status: str | None) -> int | None:
    """Map a final delivery status to the binary delay label (None if invalid)."""
    if delivery_status == "Late delivery":
        return 1
    if delivery_status in ("Shipping on time", "Advance shipping"):
        return 0
    return None


def _time_parts(order_datetime: datetime) -> dict[str, int]:
    ts = pd.Timestamp(order_datetime)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    else:
        ts = ts.tz_convert("UTC")
    return {
        "order_month": int(ts.month),
        "order_weekday": int(ts.weekday()),
        "order_hour": int(ts.hour),
        "order_quarter": int(ts.quarter),
    }


def finalize_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Add derived time features and normalise dtypes on a feature frame."""
    df = frame.copy()
    timestamps = pd.to_datetime(df["order_datetime"], utc=True)
    df["order_month"] = timestamps.dt.month
    df["order_weekday"] = timestamps.dt.weekday
    df["order_hour"] = timestamps.dt.hour
    df["order_quarter"] = timestamps.dt.quarter
    for column in NUMERIC_FEATURES:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    for column in CATEGORICAL_FEATURES:
        df[column] = df[column].astype("object")
    return df


def feature_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Build a DataFrame with exactly ``FEATURE_COLUMNS`` from feature dicts."""
    df = pd.DataFrame(rows)
    for column in FEATURE_COLUMNS:
        if column not in df.columns:
            df[column] = None
    return df[FEATURE_COLUMNS]


def feature_row(
    *,
    scheduled_days: int | None,
    order_datetime: datetime,
    order_item_count: int,
    total_quantity: int,
    order_value: float,
    shipping_mode: str | None,
    market: str | None,
    order_region: str | None,
    order_country: str | None,
    product_category: str | None,
    customer_segment: str | None,
    payment_type: str | None,
) -> dict[str, Any]:
    """Assemble a single pre-outcome feature dict (shared with training)."""
    row: dict[str, Any] = {
        "scheduled_days": scheduled_days,
        "order_item_count": order_item_count,
        "total_quantity": total_quantity,
        "order_value": order_value,
        "shipping_mode": shipping_mode,
        "market": market,
        "order_region": order_region,
        "order_country": order_country,
        "product_category": product_category,
        "customer_segment": customer_segment,
        "payment_type": payment_type,
    }
    row.update(_time_parts(order_datetime))
    return row


def _item_aggregates(session: Session) -> pd.DataFrame:
    agg_stmt = select(
        OrderItem.order_id.label("order_id"),
        func.count(OrderItem.id).label("order_item_count"),
        func.coalesce(func.sum(OrderItem.quantity), 0).label("total_quantity"),
        func.coalesce(func.sum(OrderItem.item_total), 0).label("order_value"),
    ).group_by(OrderItem.order_id)
    aggregates = pd.DataFrame(session.execute(agg_stmt).mappings().all())

    category_stmt = (
        select(
            OrderItem.order_id.label("order_id"),
            Product.category_name.label("product_category"),
        )
        .join(Product, OrderItem.product_id == Product.id)
        .order_by(OrderItem.order_id, OrderItem.id)
    )
    categories = pd.DataFrame(session.execute(category_stmt).mappings().all())
    if not categories.empty:
        # Deterministic rule shared with inference: the category of the lowest
        # OrderItem.id whose product has a non-null category.
        categories = (
            categories.dropna(subset=["product_category"])
            .drop_duplicates("order_id", keep="first")
        )
    return aggregates, categories


def build_training_frame(session: Session) -> pd.DataFrame:
    """Load verified historical, non-canceled shipments into a feature frame."""
    stmt = (
        select(
            Shipment.id.label("shipment_id"),
            Shipment.scheduled_days,
            Shipment.actual_days,
            Shipment.delivery_status,
            Order.id.label("order_id"),
            Order.order_datetime,
            Order.shipping_mode,
            Order.market,
            Order.order_region,
            Order.order_country,
            Order.payment_type,
            Customer.segment.label("customer_segment"),
        )
        .join(Order, Shipment.order_id == Order.id)
        .outerjoin(Customer, Order.customer_id == Customer.id)
        .where(Shipment.data_origin == DataOrigin.HISTORICAL)
        .where(Shipment.delivery_status.in_(VALID_DELIVERY_STATUSES))
        .where(Shipment.scheduled_days.isnot(None))
        .where(Shipment.actual_days.isnot(None))
        .where(Order.order_datetime.isnot(None))
        .where(Order.order_status != "CANCELED")
    )
    rows = session.execute(stmt).mappings().all()
    if not rows:
        return pd.DataFrame(
            columns=["shipment_id", "order_id", "order_datetime", TARGET_COLUMN, *FEATURE_COLUMNS]
        )

    base = pd.DataFrame(rows)
    aggregates, categories = _item_aggregates(session)
    if not aggregates.empty:
        base = base.merge(aggregates, on="order_id", how="left")
    else:
        base["order_item_count"] = 0
        base["total_quantity"] = 0
        base["order_value"] = 0
    if not categories.empty:
        base = base.merge(categories, on="order_id", how="left")
    else:
        base["product_category"] = None

    base["order_item_count"] = base["order_item_count"].fillna(0)
    base["total_quantity"] = base["total_quantity"].fillna(0)
    base["order_value"] = base["order_value"].fillna(0)
    base[TARGET_COLUMN] = (base["delivery_status"] == "Late delivery").astype(int)

    base = finalize_frame(base)
    return base[["shipment_id", "order_id", "order_datetime", TARGET_COLUMN, *FEATURE_COLUMNS]]

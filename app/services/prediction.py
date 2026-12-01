"""Delay-prediction service (Phase 5).

Loads the persisted scikit-learn pipeline lazily and predicts the probability of
a late delivery for an existing shipment using only pre-outcome features. The
response clearly separates the model prediction from any observed outcome.

If the model artifact is unavailable, ``ModelUnavailableError`` is raised and the
API returns 503 — Phase 4 rule-based monitoring continues to work independently.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import Order, OrderItem, Shipment
from app.db.models.enums import ShipmentStatus
from ml.features.delay import (
    FEATURE_COLUMNS,
    PREDICTION_POINT,
    VALID_DELIVERY_STATUSES,
    feature_frame,
    feature_row,
    target_from_delivery_status,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class ModelUnavailableError(RuntimeError):
    """Raised when the trained model artifact is missing or unloadable."""


class PredictionShipmentNotFound(LookupError):
    """Raised when the requested shipment does not exist."""


class ShipmentNotEligibleError(ValueError):
    """Raised when a shipment cannot be scored (canceled or missing inputs)."""


@dataclass
class PredictionResult:
    shipment_id: int
    predicted_delay: bool
    delay_probability: float
    threshold: float
    model_version: str | None
    prediction_time: datetime
    features_used: dict[str, Any]
    observed: dict[str, Any]


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


@lru_cache(maxsize=1)
def _load_cached(path_str: str, modified_ns: int):
    return joblib.load(path_str)


def clear_model_cache() -> None:
    _load_cached.cache_clear()


def model_path() -> Path:
    return _resolve(get_settings().model_path)


def model_available() -> bool:
    return model_path().exists()


def load_model():
    path = model_path()
    if not path.exists():
        raise ModelUnavailableError(f"Model artifact not found: {path}")
    try:
        return _load_cached(str(path), path.stat().st_mtime_ns)
    except Exception as exc:  # noqa: BLE001 - surface a safe, generic error
        raise ModelUnavailableError(f"Model artifact could not be loaded: {exc}") from exc


def load_metadata() -> dict[str, Any]:
    path = _resolve(get_settings().model_metadata_path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def model_info() -> dict[str, Any]:
    metadata = load_metadata()
    return {
        "available": model_available(),
        "model_version": metadata.get("model_version"),
        "trained_at": metadata.get("trained_at"),
        "prediction_point": metadata.get("prediction_point") or PREDICTION_POINT,
        "target": metadata.get("target"),
        "features": metadata.get("features") or FEATURE_COLUMNS,
        "metrics": metadata.get("chosen_model_test"),
        "limitations": metadata.get("limitations"),
    }


def _load_shipment(session: Session, shipment_id: int) -> Shipment | None:
    return session.scalars(
        select(Shipment)
        .options(
            selectinload(Shipment.order).selectinload(Order.items).selectinload(OrderItem.product),
            selectinload(Shipment.order).selectinload(Order.customer),
        )
        .where(Shipment.id == shipment_id)
    ).first()


def predict_shipment(
    session: Session, shipment_id: int, *, now: datetime | None = None
) -> PredictionResult:
    shipment = _load_shipment(session, shipment_id)
    if shipment is None:
        raise PredictionShipmentNotFound(f"Shipment {shipment_id} does not exist")

    order = shipment.order
    if (
        shipment.current_status == ShipmentStatus.CANCELED
        or shipment.delivery_status == "Shipping canceled"
    ):
        raise ShipmentNotEligibleError("canceled shipments are not eligible for delay prediction")
    if order is None or order.order_datetime is None or shipment.scheduled_days is None:
        raise ShipmentNotEligibleError(
            "insufficient pre-outcome data (scheduled_days/order_datetime)"
        )

    items = list(order.items)
    total_quantity = sum(int(item.quantity or 0) for item in items)
    order_value = sum(float(item.item_total) for item in items if item.item_total is not None)
    # Shared deterministic rule (matches training): the category of the lowest
    # OrderItem.id whose product has a category. Never rely on unordered ORM
    # relationship iteration order.
    categorized = [
        item
        for item in items
        if item.product is not None and item.product.category_name
    ]
    product_category = (
        min(categorized, key=lambda item: item.id).product.category_name
        if categorized
        else None
    )
    features = feature_row(
        scheduled_days=shipment.scheduled_days,
        order_datetime=order.order_datetime,
        order_item_count=len(items),
        total_quantity=total_quantity,
        order_value=order_value,
        shipping_mode=order.shipping_mode,
        market=order.market,
        order_region=order.order_region,
        order_country=order.order_country,
        product_category=product_category,
        customer_segment=(order.customer.segment if order.customer else None),
        payment_type=order.payment_type,
    )

    model = load_model()
    threshold = get_settings().prediction_threshold
    probabilities = model.predict_proba(feature_frame([features]))[0]
    probability = float(probabilities[1]) if len(probabilities) > 1 else float(probabilities[0])
    metadata = load_metadata()
    observed = {
        "delivery_status": shipment.delivery_status,
        "observed_is_late": (
            target_from_delivery_status(shipment.delivery_status)
            if shipment.delivery_status in VALID_DELIVERY_STATUSES
            else None
        ),
        "data_origin": shipment.data_origin.value,
        "note": "Observed outcome (if any); not used as a prediction input.",
    }
    return PredictionResult(
        shipment_id=shipment.id,
        predicted_delay=probability >= threshold,
        delay_probability=probability,
        threshold=threshold,
        model_version=metadata.get("model_version"),
        prediction_time=now or datetime.now(timezone.utc),
        features_used=features,
        observed=observed,
    )

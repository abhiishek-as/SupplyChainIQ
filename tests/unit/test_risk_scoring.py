"""Unit tests for the heuristic risk index (no database)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

from app.db.models.enums import ShipmentStatus
from app.services import risk as risk_service

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def make_shipment(**overrides):
    data = {
        "current_status": ShipmentStatus.IN_TRANSIT,
        "expected_delivery_at": NOW + timedelta(days=2),
        "scheduled_days": 3,
        "shipping_mode": "Standard Class",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def make_event(ingested_at):
    return SimpleNamespace(ingested_at=ingested_at)


def factor(result, name):
    return next(f for f in result.factors if f.name == name)


def test_overdue_pressure_boundaries():
    assert factor(risk_service.compute_risk(shipment=make_shipment(), now=NOW), "overdue_pressure").points == 0.0
    assert factor(
        risk_service.compute_risk(
            shipment=make_shipment(expected_delivery_at=NOW + timedelta(hours=12)), now=NOW
        ),
        "overdue_pressure",
    ).points == 5.0
    assert factor(
        risk_service.compute_risk(
            shipment=make_shipment(expected_delivery_at=NOW - timedelta(hours=1)), now=NOW
        ),
        "overdue_pressure",
    ).points == 15.0
    assert factor(
        risk_service.compute_risk(
            shipment=make_shipment(expected_delivery_at=NOW - timedelta(hours=25)), now=NOW
        ),
        "overdue_pressure",
    ).points == 20.0
    assert factor(
        risk_service.compute_risk(
            shipment=make_shipment(expected_delivery_at=NOW - timedelta(hours=120)), now=NOW
        ),
        "overdue_pressure",
    ).points == 35.0


def test_delay_signal():
    result = risk_service.compute_risk(
        shipment=make_shipment(current_status=ShipmentStatus.DELAY_REPORTED), now=NOW
    )
    assert factor(result, "delay_signal").points == 25.0


def test_inactivity_factor():
    ok = risk_service.compute_risk(
        shipment=make_shipment(), now=NOW,
        last_event=make_event(NOW - timedelta(hours=1)), inactivity_hours=24,
    )
    assert factor(ok, "inactivity").points == 0.0

    approaching = risk_service.compute_risk(
        shipment=make_shipment(), now=NOW,
        last_event=make_event(NOW - timedelta(hours=13)), inactivity_hours=24,
    )
    assert factor(approaching, "inactivity").points == 7.0

    stalled = risk_service.compute_risk(
        shipment=make_shipment(), now=NOW,
        last_event=make_event(NOW - timedelta(hours=25)), inactivity_hours=24,
    )
    assert factor(stalled, "inactivity").points == 15.0


def test_schedule_mode_value_exposure():
    assert factor(risk_service.compute_risk(shipment=make_shipment(scheduled_days=4), now=NOW), "schedule_exposure").points == 10.0
    assert factor(risk_service.compute_risk(shipment=make_shipment(scheduled_days=2), now=NOW), "schedule_exposure").points == 6.0
    assert factor(risk_service.compute_risk(shipment=make_shipment(scheduled_days=0), now=NOW), "schedule_exposure").points == 0.0

    assert factor(risk_service.compute_risk(shipment=make_shipment(shipping_mode="Same Day"), now=NOW), "mode_exposure").points == 10.0
    assert factor(risk_service.compute_risk(shipment=make_shipment(shipping_mode="Standard Class"), now=NOW), "mode_exposure").points == 3.0

    assert factor(risk_service.compute_risk(shipment=make_shipment(), now=NOW, order_value=Decimal("1200")), "value_exposure").points == 5.0
    assert factor(risk_service.compute_risk(shipment=make_shipment(), now=NOW, order_value=Decimal("600")), "value_exposure").points == 3.0
    assert factor(risk_service.compute_risk(shipment=make_shipment(), now=NOW, order_value=Decimal("10")), "value_exposure").points == 0.0


def test_category_bands():
    assert risk_service.categorize(None) == "insufficient_data"
    assert risk_service.categorize(0) == "low"
    assert risk_service.categorize(24.999) == "low"
    assert risk_service.categorize(25) == "medium"
    assert risk_service.categorize(49.999) == "medium"
    assert risk_service.categorize(50) == "high"
    assert risk_service.categorize(74.999) == "high"
    assert risk_service.categorize(75) == "critical"


def test_deterministic():
    shipment = make_shipment(expected_delivery_at=NOW - timedelta(days=1))
    a = risk_service.compute_risk(shipment=shipment, now=NOW, order_value=Decimal("600"))
    b = risk_service.compute_risk(shipment=shipment, now=NOW, order_value=Decimal("600"))
    assert a.score == b.score
    assert a.to_factors_json() == b.to_factors_json()


def test_missing_core_input_is_insufficient_not_low():
    result = risk_service.compute_risk(
        shipment=make_shipment(expected_delivery_at=None), now=NOW
    )
    assert result.assessed is False
    assert result.score is None
    assert result.category == "insufficient_data"
    assert "overdue_pressure" in result.missing_inputs


def test_optional_missing_reports_completeness():
    result = risk_service.compute_risk(
        shipment=make_shipment(scheduled_days=None, shipping_mode=None),
        now=NOW,
        last_event=make_event(NOW - timedelta(hours=1)),
        order_value=None,
    )
    assert result.assessed is True
    assert result.score is not None
    assert result.data_completeness == 3 / 6
    assert set(result.missing_inputs) == {"schedule_exposure", "mode_exposure", "value_exposure"}


def test_forbidden_fields_are_never_read():
    forbidden = {"delivery_status", "actual_days", "actual_delivery_at", "Late_delivery_risk"}

    class GuardedShipment:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

        def __getattr__(self, name):
            if name in forbidden:
                raise AssertionError(f"forbidden field read: {name}")
            raise AttributeError(name)

    shipment = GuardedShipment(
        current_status=ShipmentStatus.IN_TRANSIT,
        expected_delivery_at=NOW - timedelta(days=1),
        scheduled_days=3,
        shipping_mode="Standard Class",
    )
    risk_service.compute_risk(shipment=shipment, now=NOW, order_value=Decimal("600"))


def test_json_label_classes_and_weather_guard():
    result = risk_service.compute_risk(
        shipment=make_shipment(), now=NOW, last_event=make_event(NOW - timedelta(hours=1))
    )
    data = result.to_factors_json()
    assert data["label"] == "heuristic_risk_index"
    assert data["rule_version"] == "rules-v1"
    assert data["factors"]["overdue_pressure"]["class"] == "operational"
    assert data["factors"]["value_exposure"]["class"] == "exposure"
    assert data["weather_context"]["available"] is False
    assert data["weather_context"]["reason"] == "no_defensible_location_mapping"
    assert len(data["top_factors"]) <= 3
    assert data["weighted_factor_count"] == 6

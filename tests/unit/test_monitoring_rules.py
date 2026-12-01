"""Unit tests for monitoring rule evaluation (no database)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.db.models.enums import AlertSeverity, EventSourceType, EventType, ShipmentStatus
from app.services.monitoring import (
    RULE_INACTIVITY,
    RULE_OVERDUE,
    MonitoringConfig,
    evaluate_delay,
    evaluate_inactivity,
    evaluate_overdue,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
CONFIG = MonitoringConfig()


def shipment(**overrides):
    data = {
        "expected_delivery_at": NOW + timedelta(days=1),
        "current_status": ShipmentStatus.IN_TRANSIT,
        "scheduled_days": 3,
        "shipped_at": None,
        "order": None,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def event(ingested_at):
    return SimpleNamespace(
        ingested_at=ingested_at,
        event_type=EventType.IN_TRANSIT,
        source_type=EventSourceType.SIMULATOR,
        event_time=ingested_at,
        event_id="e",
    )


def test_overdue_hours_boundaries():
    assert evaluate_overdue(shipment(expected_delivery_at=NOW + timedelta(hours=5)), NOW, CONFIG).triggered is False
    result = evaluate_overdue(shipment(expected_delivery_at=NOW - timedelta(hours=1)), NOW, CONFIG)
    assert result.triggered is True and result.severity == AlertSeverity.MEDIUM
    assert evaluate_overdue(shipment(expected_delivery_at=NOW - timedelta(hours=48)), NOW, CONFIG).severity == AlertSeverity.HIGH
    assert evaluate_overdue(shipment(expected_delivery_at=NOW - timedelta(hours=120)), NOW, CONFIG).severity == AlertSeverity.CRITICAL


def test_overdue_grace_suppresses():
    config = MonitoringConfig(overdue_grace_hours=2.0)
    result = evaluate_overdue(shipment(expected_delivery_at=NOW - timedelta(hours=1)), NOW, config)
    assert result.triggered is False


def test_overdue_missing_expected_is_skipped():
    result = evaluate_overdue(shipment(expected_delivery_at=None), NOW, CONFIG)
    assert result.triggered is False
    assert result.evidence["insufficient_data"]


def test_inactivity_thresholds():
    assert evaluate_inactivity(shipment(), None, NOW, CONFIG).triggered is False
    assert evaluate_inactivity(shipment(), event(NOW - timedelta(hours=10)), NOW, CONFIG).triggered is False
    mid = evaluate_inactivity(shipment(), event(NOW - timedelta(hours=25)), NOW, CONFIG)
    assert mid.triggered is True and mid.severity == AlertSeverity.MEDIUM
    high = evaluate_inactivity(shipment(), event(NOW - timedelta(hours=49)), NOW, CONFIG)
    assert high.severity == AlertSeverity.HIGH
    assert mid.rule_id == RULE_INACTIVITY


def test_delay_rule():
    result = evaluate_delay(shipment(current_status=ShipmentStatus.DELAY_REPORTED), None)
    assert result.triggered is True and result.severity == AlertSeverity.HIGH
    assert evaluate_delay(shipment(), None).triggered is False


def test_overdue_rule_id():
    assert evaluate_overdue(shipment(), NOW, CONFIG).rule_id == RULE_OVERDUE

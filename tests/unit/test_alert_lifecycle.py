"""Unit tests for alert lifecycle transitions (no database)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.db.models import Alert
from app.db.models.enums import AlertSeverity, AlertStatus
from app.services.alerts import AlertTransitionError, acknowledge_alert, resolve_alert

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def make_alert(status: AlertStatus = AlertStatus.OPEN) -> Alert:
    return Alert(
        alert_type="OVERDUE_SHIPMENT",
        severity=AlertSeverity.HIGH,
        status=status,
        dedup_key="k",
        detected_at=NOW,
    )


def test_acknowledge_open():
    alert = make_alert()
    acknowledge_alert(alert, now=NOW)
    assert alert.status == AlertStatus.ACKNOWLEDGED
    assert alert.acknowledged_at == NOW


def test_acknowledge_is_idempotent():
    alert = make_alert(AlertStatus.ACKNOWLEDGED)
    acknowledge_alert(alert, now=NOW)
    assert alert.status == AlertStatus.ACKNOWLEDGED


def test_acknowledge_resolved_rejected():
    with pytest.raises(AlertTransitionError):
        acknowledge_alert(make_alert(AlertStatus.RESOLVED), now=NOW)


def test_resolve_from_open_and_acknowledged():
    for status in (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED):
        alert = make_alert(status)
        resolve_alert(alert, note="handled", now=NOW)
        assert alert.status == AlertStatus.RESOLVED
        assert alert.resolved_at == NOW
        assert alert.resolution_note == "handled"


def test_resolve_requires_note():
    with pytest.raises(AlertTransitionError):
        resolve_alert(make_alert(), note="  ", now=NOW)


def test_resolve_resolved_rejected():
    with pytest.raises(AlertTransitionError):
        resolve_alert(make_alert(AlertStatus.RESOLVED), note="again", now=NOW)

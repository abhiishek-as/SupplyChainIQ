"""Unit tests for alert recurrence state logic (no database)."""

from __future__ import annotations

from app.services.monitoring import build_dedup_key, should_create_alert


def test_create_only_on_false_to_true_transition():
    assert should_create_alert(False, True) is True
    assert should_create_alert(True, True) is False
    assert should_create_alert(False, False) is False
    assert should_create_alert(True, False) is False


def test_resolved_while_active_does_not_recur():
    # Condition stays triggered (previous_triggered True) -> no new alert.
    assert should_create_alert(True, True) is False


def test_dedup_key_format_and_episode():
    key = build_dedup_key("OVERDUE_SHIPMENT", 42, 2)
    assert key == "OVERDUE_SHIPMENT:shipment:42:episode:2"
    assert build_dedup_key("OVERDUE_SHIPMENT", 42, 3).endswith("episode:3")

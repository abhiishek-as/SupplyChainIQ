"""Integration tests for alert endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from app.services.monitoring import MonitoringConfig, run_monitoring
from scripts.seed_simulated_shipments import seed_simulated_shipments

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _seed(factory, prefix="alertapi"):
    with factory() as session:
        seed_simulated_shipments(session, as_of=NOW, scenario="overdue", count=2, prefix=prefix)
        run_monitoring(session, now=NOW, config=MonitoringConfig(), commit=False)
        session.commit()


def test_list_alerts_and_no_pii(api_client):
    client, factory = api_client
    _seed(factory)

    response = client.get("/api/v1/alerts")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2
    assert body["items"][0]["rule_id"] == "OVERDUE_SHIPMENT"
    assert body["items"][0]["evidence"]["simulated"] is True
    assert "email" not in response.text.lower()
    assert "password" not in response.text.lower()


def test_pagination_and_filters(api_client):
    client, factory = api_client
    _seed(factory)

    one = client.get("/api/v1/alerts", params={"limit": 1}).json()
    assert one["total"] == 2 and len(one["items"]) == 1

    high = client.get("/api/v1/alerts", params={"severity": "high"}).json()
    assert high["total"] == 2

    by_type = client.get("/api/v1/alerts", params={"alert_type": "OVERDUE_SHIPMENT"}).json()
    assert by_type["total"] == 2

    open_alerts = client.get("/api/v1/alerts", params={"status": "open"}).json()
    assert open_alerts["total"] == 2

    assert client.get("/api/v1/alerts", params={"limit": 0}).status_code == 422


def test_detail_and_404(api_client):
    client, factory = api_client
    _seed(factory)
    alert_id = client.get("/api/v1/alerts").json()["items"][0]["id"]

    detail = client.get(f"/api/v1/alerts/{alert_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == alert_id
    assert client.get("/api/v1/alerts/999999").status_code == 404


def test_lifecycle_transitions(api_client):
    client, factory = api_client
    _seed(factory)
    alert_id = client.get("/api/v1/alerts").json()["items"][0]["id"]

    ack = client.patch(f"/api/v1/alerts/{alert_id}", json={"action": "acknowledge"})
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_at"] is not None

    missing_note = client.patch(f"/api/v1/alerts/{alert_id}", json={"action": "resolve"})
    assert missing_note.status_code == 422

    resolved = client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"action": "resolve", "resolution_note": "handled manually"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolution_note"] == "handled manually"
    assert resolved.json()["resolved_at"] is not None

    invalid = client.patch(f"/api/v1/alerts/{alert_id}", json={"action": "acknowledge"})
    assert invalid.status_code == 409

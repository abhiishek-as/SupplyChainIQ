"""API-level end-to-end journey for the Phase 7 demo runbook."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.db.models import Alert, RiskAssessment
from app.db.models.enums import (
    AlertSeverity,
    AlertStatus,
    DataOrigin,
    EventType,
    RiskEntityType,
    RiskMethod,
    ShipmentStatus,
)
from tests.integration._support import make_shipment

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _seed(factory) -> dict:
    with factory() as session:
        late = make_shipment(
            session,
            "phase7-late",
            data_origin=DataOrigin.HISTORICAL,
            status=ShipmentStatus.DELIVERED,
            scheduled_days=3,
            expected_delivery_at=NOW - timedelta(days=1),
            order_datetime=NOW - timedelta(days=5),
            events=[(EventType.IN_TRANSIT, NOW - timedelta(days=2), NOW - timedelta(days=2))],
        )
        late.delivery_status = "Late delivery"
        late.actual_days = 5
        late.order.order_status = "COMPLETE"
        late.order.order_region = "Test Region"
        late.order.order_country = "Test Country"

        simulated = make_shipment(
            session,
            "phase7-simulated",
            data_origin=DataOrigin.SIMULATED,
            status=ShipmentStatus.IN_TRANSIT,
            scheduled_days=3,
            expected_delivery_at=NOW - timedelta(hours=2),
            order_datetime=NOW - timedelta(days=2),
        )
        simulated.order.order_region = "Test Region"
        simulated.order.order_country = "Test Country"

        session.add(
            RiskAssessment(
                entity_type=RiskEntityType.SHIPMENT,
                entity_id=simulated.id,
                shipment_id=simulated.id,
                method=RiskMethod.RULE,
                score=85,
                category="high",
                factors={"rule_version": "rules-v1", "score": 85},
                model_version="rules-v1",
                assessed_at=NOW,
            )
        )
        alert = Alert(
            alert_type="OVERDUE_SHIPMENT",
            severity=AlertSeverity.HIGH,
            entity_type=RiskEntityType.SHIPMENT,
            entity_id=simulated.id,
            shipment_id=simulated.id,
            rule_id="OVERDUE_SHIPMENT",
            dedup_key="phase7-demo:1",
            status=AlertStatus.OPEN,
            evidence={"simulated": True},
            detected_at=NOW,
        )
        session.add(alert)
        session.commit()
        return {
            "late_id": late.id,
            "simulated_id": simulated.id,
            "source_order_id": late.order.source_order_id,
            "alert_id": alert.id,
        }


def test_core_demo_journey(api_client):
    client, factory = api_client
    seeded = _seed(factory)

    overview = client.get("/api/v1/dashboard/overview")
    assert overview.status_code == 200
    kpis = overview.json()["kpis"]
    assert kpis["historical_delivered"] == 1
    assert kpis["late_shipments"] == 1
    assert kpis["high_risk_shipments"] == 1
    assert kpis["open_alerts"] == 1
    assert kpis["simulated_shipments"] == 1

    search = client.get("/api/v1/shipments", params={"q": str(seeded["source_order_id"])})
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["id"] == seeded["late_id"]

    detail = client.get(f"/api/v1/shipments/{seeded['late_id']}")
    assert detail.status_code == 200
    assert detail.json()["delivery_status"] == "Late delivery"

    events = client.get(f"/api/v1/shipments/{seeded['late_id']}/events")
    assert events.status_code == 200
    assert events.json()["items"]

    risk = client.get(f"/api/v1/shipments/{seeded['simulated_id']}/risk")
    assert risk.status_code == 200
    assert risk.json()["category"] == "high"

    alerts = client.get("/api/v1/alerts")
    assert alerts.status_code == 200
    assert alerts.json()["items"]
    alert_id = seeded["alert_id"]

    acknowledged = client.patch(f"/api/v1/alerts/{alert_id}", json={"action": "acknowledge"})
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "acknowledged"

    resolved = client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"action": "resolve", "resolution_note": "Demo journey resolved."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    invalid = client.patch(f"/api/v1/alerts/{alert_id}", json={"action": "acknowledge"})
    assert invalid.status_code == 409

    health = client.get("/api/v1/dashboard/data-health")
    assert health.status_code == 200
    assert health.json()["counts_by_origin"]["historical"] == 1
    assert health.json()["counts_by_origin"]["simulated"] == 1

    model = client.get("/api/v1/model/info")
    assert model.status_code == 200
    assert "available" in model.json()

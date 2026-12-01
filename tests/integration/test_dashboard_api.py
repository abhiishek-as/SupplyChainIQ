"""Integration tests for dashboard aggregation and reporting views (Phase 6)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.db.models import Alert, DataQualityResult, IngestionRun, RiskAssessment
from app.db.models.enums import (
    AlertSeverity,
    AlertStatus,
    DataOrigin,
    DataQualitySeverity,
    IngestionStatus,
    RiskEntityType,
    RiskMethod,
    ShipmentStatus,
)
from tests.integration._support import make_shipment

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _seed(factory):
    with factory() as session:
        late = make_shipment(
            session, "dash-late",
            data_origin=DataOrigin.HISTORICAL, status=ShipmentStatus.DELIVERED,
            scheduled_days=3, expected_delivery_at=NOW - timedelta(days=1),
            order_datetime=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        late.delivery_status = "Late delivery"
        late.actual_days = 5
        late.order.order_region = "Test Region"
        late.order.order_country = "Test Country"
        late.order.order_status = "COMPLETE"

        on_time = make_shipment(
            session, "dash-on-time",
            data_origin=DataOrigin.HISTORICAL, status=ShipmentStatus.DELIVERED,
            scheduled_days=3, expected_delivery_at=NOW - timedelta(days=2),
            order_datetime=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        on_time.delivery_status = "Shipping on time"
        on_time.actual_days = 2
        on_time.order.order_region = "Test Region"
        on_time.order.order_country = "Test Country"
        on_time.order.order_status = "COMPLETE"

        canceled = make_shipment(
            session, "dash-canceled",
            data_origin=DataOrigin.HISTORICAL, status=ShipmentStatus.CANCELED,
            scheduled_days=3, expected_delivery_at=NOW - timedelta(days=3),
            order_datetime=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        canceled.delivery_status = "Shipping canceled"
        canceled.order.order_region = "Test Region"
        canceled.order.order_country = "Test Country"
        canceled.order.order_status = "COMPLETE"

        simulated = make_shipment(
            session, "dash-simulated",
            data_origin=DataOrigin.SIMULATED, status=ShipmentStatus.IN_TRANSIT,
            scheduled_days=3, expected_delivery_at=NOW + timedelta(days=1),
            order_datetime=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )
        simulated.order.order_region = "Simulated Region"
        simulated.order.order_country = "Simulated Country"
        simulated.order.order_status = "PROCESSING"

        session.add(RiskAssessment(
            entity_type=RiskEntityType.SHIPMENT,
            entity_id=simulated.id,
            shipment_id=simulated.id,
            method=RiskMethod.RULE,
            score=80,
            category="high",
            factors={"rule_version": "rules-v1", "score": 80},
            model_version="rules-v1",
            assessed_at=NOW,
        ))
        session.add(Alert(
            alert_type="OVERDUE_SHIPMENT",
            severity=AlertSeverity.HIGH,
            entity_type=RiskEntityType.SHIPMENT,
            entity_id=simulated.id,
            shipment_id=simulated.id,
            rule_id="OVERDUE_SHIPMENT",
            dedup_key="dash-test:1",
            status=AlertStatus.OPEN,
            evidence={"simulated": True},
            detected_at=NOW,
        ))
        run = IngestionRun(
            source_name="dataco",
            source_file="test.csv",
            status=IngestionStatus.COMPLETED,
            started_at=NOW - timedelta(minutes=10),
            finished_at=NOW - timedelta(minutes=1),
            rows_read=10,
            rows_inserted=10,
            rows_skipped=0,
            rows_failed=0,
        )
        session.add(run)
        session.flush()
        session.add(DataQualityResult(
            ingestion_run_id=run.id,
            check_name="row_validation",
            severity=DataQualitySeverity.WARNING,
            passed=False,
            affected_count=1,
            details={},
        ))
        session.commit()
        return {
            "late_id": late.id,
            "late_source_order_id": late.order.source_order_id,
            "simulated_id": simulated.id,
            "run_id": run.id,
        }


def test_overview_kpis_and_reconciliation(api_client):
    client, factory = api_client
    seeded = _seed(factory)

    response = client.get("/api/v1/dashboard/overview")
    assert response.status_code == 200
    body = response.json()
    kpis = body["kpis"]

    assert kpis["total_shipments"] == 4
    assert kpis["historical_shipments"] == 3
    assert kpis["simulated_shipments"] == 1
    assert kpis["historical_delivered"] == 2
    assert kpis["late_shipments"] == 1
    assert kpis["on_time_rate"] == 0.5
    assert kpis["late_rate"] == 0.5
    assert kpis["canceled_shipments"] == 1
    assert kpis["active_shipments"] == 1
    assert kpis["high_risk_shipments"] == 1
    assert kpis["open_alerts"] == 1

    assert body["risk_distribution"] == [{"label": "high", "value": 1}]
    assert body["alerts_by_severity"] == [{"label": "high", "value": 1}]
    status = {row["label"]: row["value"] for row in body["delivery_status_distribution"]}
    assert status == {"Late delivery": 1, "Shipping on time": 1, "Shipping canceled": 1}
    assert len(body["volume_trend"]) >= 1
    assert body["regions"][0]["region"] == "Test Region"
    assert body["regions"][0]["shipments"] == 2
    assert len(body["recent_critical"]) == 1
    assert body["recent_critical"][0]["shipment_id"] == seeded["simulated_id"]

    # Reconcile the API totals with the SQL reporting view directly.
    with factory() as session:
        view_total = session.execute(text("SELECT count(*) FROM vw_shipment_overview")).scalar()
    assert view_total == kpis["total_shipments"]


def test_data_health_endpoint(api_client):
    client, factory = api_client
    seeded = _seed(factory)

    response = client.get("/api/v1/dashboard/data-health")
    assert response.status_code == 200
    body = response.json()
    assert body["counts_by_origin"] == {"historical": 3, "simulated": 1}
    assert body["active_alerts"] == 1
    assert body["risk_assessments"] == 1
    assert body["shipment_events"] == 0
    assert body["latest_ingestion"]["id"] == seeded["run_id"]
    assert body["latest_ingestion"]["failed_checks"] == 1
    assert body["data_freshness"]["last_ingestion_at"] is not None
    assert "available" in body["model"]


def test_shipment_search_and_sort(api_client):
    client, factory = api_client
    seeded = _seed(factory)

    search = client.get("/api/v1/shipments", params={"q": str(seeded["late_source_order_id"])})
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["id"] == seeded["late_id"]

    sorted_desc = client.get(
        "/api/v1/shipments", params={"sort": "id", "order": "desc", "limit": 10}
    ).json()
    ids = [item["id"] for item in sorted_desc["items"]]
    assert ids == sorted(ids, reverse=True)

    sorted_expected = client.get(
        "/api/v1/shipments", params={"sort": "expected_delivery_at", "order": "asc", "limit": 10}
    ).json()
    expected = [
        item["expected_delivery_at"]
        for item in sorted_expected["items"]
        if item["expected_delivery_at"]
    ]
    assert expected == sorted(expected)

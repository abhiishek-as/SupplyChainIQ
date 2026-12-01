"""Integration tests for risk index endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from app.services.monitoring import MonitoringConfig, run_monitoring
from scripts.seed_simulated_shipments import seed_simulated_shipments
from tests.integration._support import make_shipment

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _seed(factory, prefix="riskapi"):
    with factory() as session:
        ids = seed_simulated_shipments(
            session, as_of=NOW, scenario="overdue", count=2, prefix=prefix
        )
        run_monitoring(session, now=NOW, config=MonitoringConfig(), commit=False)
        session.commit()
        return ids


def test_latest_risks(api_client):
    client, factory = api_client
    _seed(factory)

    response = client.get("/api/v1/risks/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    item = body["items"][0]
    assert item["label"] == "heuristic_risk_index"
    assert item["method"] == "rule"
    assert item["model_version"] == "rules-v1"
    assert item["assessed"] is True
    assert item["score"] is not None
    assert item["data_completeness"] > 0
    assert "email" not in response.text.lower()


def test_category_and_min_score_filters(api_client):
    client, factory = api_client
    _seed(factory)

    medium = client.get("/api/v1/risks/latest", params={"category": "medium"}).json()
    assert medium["total"] == 2
    high = client.get("/api/v1/risks/latest", params={"category": "high"}).json()
    assert high["total"] == 0
    none_high = client.get("/api/v1/risks/latest", params={"min_score": 100}).json()
    assert none_high["total"] == 0


def test_insufficient_data_null_score_and_min_score_exclusion(api_client):
    client, factory = api_client
    _seed(factory)
    with factory() as session:
        shipment = make_shipment(session, "risk-insufficient", expected_delivery_at=None)
        run_monitoring(session, now=NOW, config=MonitoringConfig(), commit=False)
        session.commit()
        shipment_id = shipment.id

    insufficient = client.get(
        "/api/v1/risks/latest", params={"category": "insufficient_data"}
    ).json()
    assert insufficient["total"] == 1
    item = insufficient["items"][0]
    assert item["shipment_id"] == shipment_id
    assert item["score"] is None
    assert item["assessed"] is False

    scored = client.get("/api/v1/risks/latest", params={"min_score": 0}).json()
    assert shipment_id not in [row["shipment_id"] for row in scored["items"]]


def test_shipment_risk_endpoint(api_client):
    client, factory = api_client
    shipment_ids = _seed(factory)

    response = client.get(f"/api/v1/shipments/{shipment_ids[0]}/risk")
    assert response.status_code == 200
    assert response.json()["shipment_id"] == shipment_ids[0]
    assert client.get("/api/v1/shipments/999999/risk").status_code == 404

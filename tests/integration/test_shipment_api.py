"""Integration tests for shipment, order and event REST endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from app.db.models.enums import EventSourceType, EventType
from app.services.events import ingest_shipment_event
from tests.integration._support import seed_shipment_data


def test_shipment_list_returns_paginated_results(api_client):
    client, factory = api_client
    seed_shipment_data(factory)

    response = client.get("/api/v1/shipments")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 3
    assert body["limit"] == 50 and body["offset"] == 0


def test_shipment_pagination(api_client):
    client, factory = api_client
    seed_shipment_data(factory)

    first = client.get("/api/v1/shipments", params={"limit": 2, "offset": 0}).json()
    second = client.get("/api/v1/shipments", params={"limit": 2, "offset": 2}).json()
    assert first["total"] == 3 and len(first["items"]) == 2
    assert second["total"] == 3 and len(second["items"]) == 1


def test_shipment_invalid_pagination_is_rejected(api_client):
    client, factory = api_client
    seed_shipment_data(factory)
    assert client.get("/api/v1/shipments", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/shipments", params={"limit": 500}).status_code == 422
    assert client.get("/api/v1/shipments", params={"offset": -1}).status_code == 422


def test_shipment_filters(api_client):
    client, factory = api_client
    seed_shipment_data(factory)

    delivered = client.get("/api/v1/shipments", params={"status": "delivered"}).json()
    in_transit = client.get("/api/v1/shipments", params={"status": "in_transit"}).json()
    late = client.get("/api/v1/shipments", params={"risk": "late"}).json()
    assert delivered["total"] == 2
    assert in_transit["total"] == 1
    assert late["total"] == 1
    assert late["items"][0]["delivery_status"] == "Late delivery"


def test_shipment_detail_and_404(api_client):
    client, factory = api_client
    ids = seed_shipment_data(factory)

    response = client.get(f"/api/v1/shipments/{ids['shipment_ids'][0]}")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == ids["shipment_ids"][0]
    assert body["order"]["source_order_id"] == 100
    assert "created_at" in body

    assert client.get("/api/v1/shipments/999999").status_code == 404


def test_order_endpoint_returns_items_and_shipments(api_client):
    client, factory = api_client
    ids = seed_shipment_data(factory)

    response = client.get(f"/api/v1/orders/{ids['order_ids'][0]}")
    assert response.status_code == 200
    body = response.json()
    assert body["source_order_id"] == 100
    assert len(body["items"]) == 2
    assert len(body["shipment_ids"]) == 1

    assert client.get("/api/v1/orders/999999").status_code == 404


def test_event_history_is_ordered(api_client):
    client, factory = api_client
    ids = seed_shipment_data(factory)
    shipment_id = ids["shipment_ids"][0]
    with factory() as session:
        ingest_shipment_event(
            session, shipment_id=shipment_id, event_id="hist-1",
            event_type=EventType.IN_TRANSIT,
            event_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
            source_type=EventSourceType.SIMULATOR,
        )
        ingest_shipment_event(
            session, shipment_id=shipment_id, event_id="hist-0",
            event_type=EventType.CREATED,
            event_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            source_type=EventSourceType.SIMULATOR,
        )
        session.commit()

    response = client.get(f"/api/v1/shipments/{shipment_id}/events")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [e["event_type"] for e in body["items"]] == ["created", "in_transit"]
    assert body["items"][0]["source_type"] == "simulator"

    assert client.get("/api/v1/shipments/999999/events").status_code == 404


def test_api_responses_do_not_expose_pii(api_client):
    client, factory = api_client
    ids = seed_shipment_data(factory)
    text = client.get("/api/v1/shipments").text.lower()
    text += client.get(f"/api/v1/shipments/{ids['shipment_ids'][0]}").text.lower()
    text += client.get(f"/api/v1/orders/{ids['order_ids'][0]}").text.lower()
    for forbidden in ("email", "password", "customer_fname", "customer_lname", "street"):
        assert forbidden not in text


def test_event_endpoint_creates_and_dedupes(api_client):
    client, factory = api_client
    ids = seed_shipment_data(factory)
    shipment_id = ids["shipment_ids"][0]
    payload = {
        "shipment_id": shipment_id,
        "event_id": "api-evt-1",
        "event_type": "in_transit",
        "event_time": "2026-01-05T10:00:00Z",
        "source_type": "simulator",
    }
    first = client.post("/api/v1/events", json=payload)
    assert first.status_code == 200
    assert first.json()["created"] is True
    assert first.json()["current_status"] == "in_transit"

    duplicate = client.post("/api/v1/events", json=payload)
    assert duplicate.status_code == 200
    assert duplicate.json()["created"] is False

    missing = client.post(
        "/api/v1/events",
        json={**payload, "shipment_id": 999999, "event_id": "api-evt-missing"},
    )
    assert missing.status_code == 404

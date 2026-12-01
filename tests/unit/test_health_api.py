"""Unit tests for model metadata and the /health endpoint (no database needed)."""

from __future__ import annotations

import app.db.models  # noqa: F401 - registers models on Base.metadata
from fastapi.testclient import TestClient

from app.db.base import Base
from app.main import app

EXPECTED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
    "shipments",
    "shipment_events",
    "suppliers",
    "warehouses",
    "inventory_records",
    "risk_assessments",
    "alerts",
}


def test_metadata_has_expected_tables():
    assert EXPECTED_TABLES <= set(Base.metadata.tables.keys())


def test_health_returns_ok():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "SupplyChainIQ"
    assert "environment" in body


def test_health_does_not_expose_credentials():
    client = TestClient(app)
    text = client.get("/health").text.lower()
    assert "password" not in text
    assert "postgresql" not in text
    assert "replace_with_a_local_password" not in text

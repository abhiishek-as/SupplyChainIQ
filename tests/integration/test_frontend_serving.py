"""Tests for serving the Phase 6 control-tower frontend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_root_redirects_to_dashboard():
    client = TestClient(app)
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/dashboard/"


def test_dashboard_index_served():
    client = TestClient(app)
    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "SupplyChainIQ" in response.text
    assert "Control Tower" in response.text


def test_dashboard_assets_served():
    client = TestClient(app)
    css = client.get("/dashboard/styles.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert "--teal" in css.text

    js = client.get("/dashboard/app.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert "/api/v1" in js.text

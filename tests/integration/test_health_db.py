"""Integration tests for the /health/db endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.db.session import get_engine
from app.main import app


def test_health_db_ok(engine):
    client = TestClient(app)
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}


def test_health_db_unavailable(engine):
    bad_engine = create_engine(
        "postgresql+psycopg://user:wrong@127.0.0.1:5999/does_not_exist",
        connect_args={"connect_timeout": 2},
    )
    app.dependency_overrides[get_engine] = lambda: bad_engine
    try:
        client = TestClient(app)
        response = client.get("/health/db")
        assert response.status_code == 503
        body = response.text.lower()
        assert "password" not in body
        assert "postgresql" not in body
        assert "wrong" not in body
    finally:
        app.dependency_overrides.clear()
        bad_engine.dispose()


def test_health_db_response_has_no_credentials(engine):
    client = TestClient(app)
    text = client.get("/health/db").text.lower()
    assert "password" not in text
    assert "postgresql" not in text
    assert "replace_with_a_local_password" not in text

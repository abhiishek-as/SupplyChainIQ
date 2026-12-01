"""Integration tests for weather retrieval storage (mocked HTTP, no network)."""

from __future__ import annotations

from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select

from app.db.models import WeatherObservation
from app.db.models.enums import DataOrigin, WeatherKind
from app.services.weather import WeatherError, collect_weather

PAYLOAD = {
    "latitude": 1.29,
    "longitude": 103.85,
    "current": {
        "time": "2026-12-01T12:00",
        "temperature_2m": 30.5,
        "precipitation": 0.0,
        "weather_code": 1,
        "wind_speed_10m": 12.3,
    },
}

BASE_URL = "https://api.open-meteo.com"


def _client(payload):
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)))


def test_current_weather_is_stored_with_provenance(db_session):
    client = _client(PAYLOAD)
    try:
        observation = collect_weather(
            db_session, location_name="Sample Port", latitude=1.29, longitude=103.85,
            client=client, base_url=BASE_URL,
        )
        db_session.refresh(observation)
        assert observation.provider == "open-meteo"
        assert observation.kind == WeatherKind.CURRENT
        assert observation.observation_time is not None
        assert observation.forecast_time is None
        assert observation.retrieval_time is not None
        assert observation.data_origin == DataOrigin.EXTERNAL
        assert observation.temperature_c == Decimal("30.5")
        assert observation.wind_speed_kmh == Decimal("12.3")
        assert observation.weather_code == 1
        assert observation.raw_response["current"]["weather_code"] == 1
    finally:
        client.close()


def test_forecast_weather_sets_forecast_time(db_session):
    client = _client(PAYLOAD)
    try:
        observation = collect_weather(
            db_session, location_name="Sample Port", latitude=1.29, longitude=103.85,
            client=client, base_url=BASE_URL, kind=WeatherKind.FORECAST,
        )
        db_session.refresh(observation)
        assert observation.kind == WeatherKind.FORECAST
        assert observation.forecast_time is not None
        assert observation.observation_time is None
        assert observation.data_origin == DataOrigin.EXTERNAL
    finally:
        client.close()


def test_invalid_response_raises_and_stores_nothing(db_session):
    client = _client({"current": {}})
    try:
        with pytest.raises(WeatherError):
            collect_weather(
                db_session, location_name="Sample Port", latitude=1.29, longitude=103.85,
                client=client, base_url=BASE_URL,
            )
    finally:
        client.close()
    assert int(
        db_session.scalar(select(func.count()).select_from(WeatherObservation)) or 0
    ) == 0

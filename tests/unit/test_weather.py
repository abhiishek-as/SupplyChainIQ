"""Unit tests for Open-Meteo parsing and fetching (mocked HTTP, no network)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from app.db.models.enums import WeatherKind
from app.services.weather import (
    WeatherError,
    fetch_open_meteo,
    parse_open_meteo,
)

VALID_PAYLOAD = {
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


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parse_valid_current_payload():
    reading = parse_open_meteo(VALID_PAYLOAD)
    assert reading.kind == WeatherKind.CURRENT
    assert reading.temperature_c == Decimal("30.5")
    assert reading.precipitation_mm == Decimal("0.0")
    assert reading.wind_speed_kmh == Decimal("12.3")
    assert reading.weather_code == 1
    assert reading.observation_time == datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert reading.forecast_time is None


def test_parse_forecast_sets_forecast_time():
    reading = parse_open_meteo(VALID_PAYLOAD, kind=WeatherKind.FORECAST)
    assert reading.observation_time is None
    assert reading.forecast_time is not None


def test_parse_missing_current_raises():
    with pytest.raises(WeatherError):
        parse_open_meteo({"latitude": 1.29})


def test_parse_invalid_time_raises():
    with pytest.raises(WeatherError):
        parse_open_meteo({"current": {"time": "nope"}})


def test_fetch_success():
    client = _client(lambda request: httpx.Response(200, json=VALID_PAYLOAD))
    with client:
        reading, raw = fetch_open_meteo(client, 1.29, 103.85, base_url=BASE_URL)
    assert reading.temperature_c == Decimal("30.5")
    assert raw["current"]["weather_code"] == 1


def test_fetch_retries_then_succeeds():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": "busy"})
        return httpx.Response(200, json=VALID_PAYLOAD)

    client = _client(handler)
    with client:
        reading, _ = fetch_open_meteo(
            client, 1.29, 103.85, base_url=BASE_URL, max_retries=1, sleep=lambda s: None
        )
    assert reading.temperature_c == Decimal("30.5")
    assert calls["n"] == 2


def test_fetch_timeout_raises_after_retries():
    def handler(request):
        raise httpx.TimeoutException("timed out")

    client = _client(handler)
    with client, pytest.raises(WeatherError):
        fetch_open_meteo(
            client, 1.29, 103.85, base_url=BASE_URL, max_retries=1, sleep=lambda s: None
        )


def test_fetch_http_error_raises():
    client = _client(lambda request: httpx.Response(500, json={"error": "server"}))
    with client, pytest.raises(WeatherError):
        fetch_open_meteo(client, 1.29, 103.85, base_url=BASE_URL, max_retries=0)


def test_fetch_invalid_json_body_raises():
    client = _client(lambda request: httpx.Response(200, json={"current": {}}))
    with client, pytest.raises(WeatherError):
        fetch_open_meteo(client, 1.29, 103.85, base_url=BASE_URL, max_retries=0)

"""Open-Meteo weather integration (Phase 3).

Retrieves current/forecast weather for explicitly supplied coordinates, parses
and validates the response, and stores it as **external** data with provenance
and separate observation/forecast and retrieval timestamps.

The DataCo dataset has no shipment GPS coordinates (its Latitude/Longitude
describe a store location), so weather is never auto-attributed to a shipment
here. Callers must supply defensible coordinates. Forecast data is labelled as
forecast and never presented as observed history.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

import httpx
from sqlalchemy.orm import Session

from app.db.models import WeatherObservation
from app.db.models.enums import DataOrigin, WeatherKind

CURRENT_FIELDS = "temperature_2m,precipitation,weather_code,wind_speed_10m"
DEFAULT_PROVIDER = "open-meteo"


class WeatherError(RuntimeError):
    """Raised when weather data cannot be retrieved or validated."""


@dataclass
class WeatherReading:
    kind: WeatherKind
    observation_time: datetime | None
    forecast_time: datetime | None
    temperature_c: Decimal | None
    precipitation_mm: Decimal | None
    wind_speed_kmh: Decimal | None
    weather_code: int | None


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_open_meteo(payload: dict[str, Any], kind: WeatherKind = WeatherKind.CURRENT) -> WeatherReading:
    """Validate and parse an Open-Meteo ``current`` payload."""
    if not isinstance(payload, dict):
        raise WeatherError("Invalid payload: expected an object")
    current = payload.get("current")
    if not isinstance(current, dict):
        raise WeatherError("Invalid payload: missing 'current' block")

    parsed_time = _parse_time(current.get("time"))
    if parsed_time is None:
        raise WeatherError("Invalid payload: missing or invalid current.time")

    return WeatherReading(
        kind=kind,
        observation_time=parsed_time if kind == WeatherKind.CURRENT else None,
        forecast_time=parsed_time if kind == WeatherKind.FORECAST else None,
        temperature_c=_to_decimal(current.get("temperature_2m")),
        precipitation_mm=_to_decimal(current.get("precipitation")),
        wind_speed_kmh=_to_decimal(current.get("wind_speed_10m")),
        weather_code=_to_int(current.get("weather_code")),
    )


def build_forecast_params(latitude: float, longitude: float, timezone_name: str = "UTC") -> dict[str, Any]:
    return {
        "latitude": latitude,
        "longitude": longitude,
        "current": CURRENT_FIELDS,
        "timezone": timezone_name,
    }


def fetch_open_meteo(
    client: httpx.Client,
    latitude: float,
    longitude: float,
    *,
    base_url: str,
    kind: WeatherKind = WeatherKind.CURRENT,
    max_retries: int = 2,
    backoff_seconds: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[WeatherReading, dict[str, Any]]:
    """Fetch and parse a reading, retrying transient failures."""
    url = base_url.rstrip("/") + "/v1/forecast"
    params = build_forecast_params(latitude, longitude)
    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            response = client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            return parse_open_meteo(payload, kind), payload
        except (httpx.HTTPError, ValueError, WeatherError) as exc:
            last_error = exc
            if attempt < max_retries:
                sleep(backoff_seconds * (2 ** attempt))
                continue
            raise WeatherError(f"Open-Meteo request failed: {exc}") from exc

    raise WeatherError(f"Open-Meteo request failed: {last_error}")


def default_client(timeout_seconds: float = 10.0) -> httpx.Client:
    return httpx.Client(timeout=timeout_seconds, follow_redirects=True)


def store_weather_observation(
    session: Session,
    *,
    location_name: str,
    latitude: float,
    longitude: float,
    reading: WeatherReading,
    raw_response: dict[str, Any],
    provider: str = DEFAULT_PROVIDER,
) -> WeatherObservation:
    observation = WeatherObservation(
        provider=provider,
        location_name=location_name,
        latitude=Decimal(str(latitude)),
        longitude=Decimal(str(longitude)),
        kind=reading.kind,
        observation_time=reading.observation_time,
        forecast_time=reading.forecast_time,
        retrieval_time=datetime.now(timezone.utc),
        temperature_c=reading.temperature_c,
        precipitation_mm=reading.precipitation_mm,
        wind_speed_kmh=reading.wind_speed_kmh,
        weather_code=reading.weather_code,
        data_origin=DataOrigin.EXTERNAL,
        raw_response=raw_response,
    )
    session.add(observation)
    session.flush()
    return observation


def collect_weather(
    session: Session,
    *,
    location_name: str,
    latitude: float,
    longitude: float,
    client: httpx.Client,
    base_url: str,
    kind: WeatherKind = WeatherKind.CURRENT,
    max_retries: int = 2,
    sleep: Callable[[float], None] = time.sleep,
) -> WeatherObservation:
    reading, raw = fetch_open_meteo(
        client,
        latitude,
        longitude,
        base_url=base_url,
        kind=kind,
        max_retries=max_retries,
        sleep=sleep,
    )
    return store_weather_observation(
        session,
        location_name=location_name,
        latitude=latitude,
        longitude=longitude,
        reading=reading,
        raw_response=raw,
    )

"""Fetch and store Open-Meteo weather for an explicit, defensible location.

Usage (PowerShell, repository root):

    $env:WEATHER_API_ENABLED="true"
    python scripts/fetch_weather.py --location "Sample Port" --lat 1.29 --lon 103.85
    python scripts/fetch_weather.py --location "Sample Port" --lat 1.29 --lon 103.85 --kind forecast

Coordinates are supplied explicitly. This never treats DataCo customer/store
locations as shipment GPS and never fabricates historical observations.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.models.enums import WeatherKind  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.services.weather import (  # noqa: E402
    WeatherError,
    collect_weather,
    default_client,
)


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Fetch and store Open-Meteo weather data.")
    parser.add_argument("--location", required=True, help="Human-readable location label.")
    parser.add_argument("--lat", type=float, required=True, help="Latitude (-90..90).")
    parser.add_argument("--lon", type=float, required=True, help="Longitude (-180..180).")
    parser.add_argument("--kind", choices=["current", "forecast"], default="current")
    parser.add_argument("--force", action="store_true", help="Run even if WEATHER_API_ENABLED is false.")
    args = parser.parse_args(argv)

    if not settings.weather_api_enabled and not args.force:
        print(
            "Weather integration is disabled (WEATHER_API_ENABLED=false). "
            "Set WEATHER_API_ENABLED=true or pass --force.",
            file=sys.stderr,
        )
        return 1

    if not (-90 <= args.lat <= 90) or not (-180 <= args.lon <= 180):
        print("ERROR: latitude/longitude out of range.", file=sys.stderr)
        return 1

    client = default_client(settings.weather_timeout_seconds)
    session = get_sessionmaker()()
    try:
        observation = collect_weather(
            session,
            location_name=args.location,
            latitude=args.lat,
            longitude=args.lon,
            client=client,
            base_url=settings.weather_api_base_url,
            kind=WeatherKind(args.kind),
            max_retries=settings.weather_max_retries,
        )
        session.commit()
        print("Weather stored (external API data)")
        print(f"  id            : {observation.id}")
        print(f"  location      : {observation.location_name}")
        print(f"  kind          : {observation.kind.value}")
        print(f"  temperature_c : {observation.temperature_c}")
        print(f"  precipitation : {observation.precipitation_mm}")
        print(f"  wind_speed_kmh: {observation.wind_speed_kmh}")
        print(f"  weather_code  : {observation.weather_code}")
        print(f"  retrieved_at  : {observation.retrieval_time}")
        return 0
    except WeatherError as exc:
        session.rollback()
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())

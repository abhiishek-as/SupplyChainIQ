# SupplyChainIQ — Weather Integration (Open-Meteo, Phase 3)

**Status:** Phase 3 deliverable
**Code:** `app/services/weather.py`, CLI `scripts/fetch_weather.py`
**Table:** `weather_observations`
**Scope:** retrieval, validation and storage only — **no risk scoring** (Phase 4).

---

## 1. Provider

Open-Meteo forecast API (`https://api.open-meteo.com/v1/forecast`). **No API key
is required** for normal forecast/current usage.

Requested current fields: `temperature_2m`, `precipitation`, `weather_code`,
`wind_speed_10m` (timezone UTC).

## 2. Location policy (defensible mapping)

The DataCo dataset has **no shipment GPS coordinates**; its `Latitude`/`Longitude`
describe a *store* location. To avoid pretending customer/store points are live
shipment positions, weather is fetched only for **explicit coordinates supplied by
the operator**, labelled with a location name. Weather is stored as **external**
context and is never auto-attributed to a shipment in this phase.

## 3. Configuration (`.env`)

```
WEATHER_API_ENABLED=false          # feature toggle (disabled by default)
WEATHER_API_BASE_URL=https://api.open-meteo.com
WEATHER_TIMEOUT_SECONDS=10
WEATHER_MAX_RETRIES=2
```

## 4. Behaviour

- **Retries** transient failures (timeouts, network errors, HTTP errors, bad
  JSON) with exponential backoff up to `WEATHER_MAX_RETRIES`.
- After exhausting retries raises `WeatherError`; the application never crashes on
  an API failure.
- **Validation**: the `current` block and its `time` are required; malformed
  responses raise `WeatherError` and store nothing.
- Retrieval is on-demand (CLI) rather than repeated automatically, avoiding
  unnecessary requests.

## 5. Stored data & provenance (`weather_observations`)

| Column | Meaning |
|---|---|
| provider | `open-meteo` |
| location_name | operator-supplied label |
| latitude, longitude | explicit coordinates (not GPS tracking) |
| kind | `current` or `forecast` |
| observation_time | time of a current reading |
| forecast_time | time of a forecast reading |
| retrieval_time | when we fetched it |
| temperature_c, precipitation_mm, wind_speed_kmh, weather_code | values |
| data_origin | always `external` |
| raw_response | full JSON payload (JSONB) |

Forecast data is labelled `kind=forecast` and **never** presented as observed
history.

## 6. Commands

```powershell
$env:WEATHER_API_ENABLED="true"
python scripts/fetch_weather.py --location "Singapore Port (explicit)" --lat 1.2644 --lon 103.8400
python scripts/fetch_weather.py --location "Singapore Port (explicit)" --lat 1.2644 --lon 103.8400 --kind forecast
```

Verified live fetch stored an observation (`data_origin=external`, current kind,
temperature 28.2 °C, precipitation 0.3 mm, wind 7.0 km/h, weather_code 55).

## 7. Tests

Weather tests use `httpx.MockTransport` (no live internet): valid parsing,
forecast vs current, missing/invalid payload, HTTP error, retry-then-success,
timeout handling, and storage provenance/timestamps.

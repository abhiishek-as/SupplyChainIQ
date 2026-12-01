# SupplyChainIQ

Real-Time Supply Chain Disruption & Risk Intelligence Platform.

A Python-centric supply-chain monitoring and risk-intelligence platform:
historical data is ingested and validated, shipment events are processed,
operational rules raise alerts, and analytics/ML surface delay and supplier
risk. See the planning documents in [`docs/`](./docs) for the full design.

---

## Phase status

| Phase | Status |
|---|---|
| **1 — Project setup & dataset audit** | ✅ Implemented |
| **2 — Database & backend foundation** | ✅ Implemented |
| **3 — Ingestion, shipment APIs & event processing** | ✅ Implemented |
| **4 — Monitoring, risk scoring & alerts** | ✅ Implemented |
| **5 — ML delay prediction** | ✅ Implemented |
| **6 — Frontend & reporting** | ✅ Implemented |
| 7 — Testing, deployment & demo | ⬜ Not started |

## Phase 1 — dataset audit

- Dataset audit script: `scripts/audit_dataset.py` (read-only).
- Sample-fixture generator: `scripts/make_sample_fixture.py`.
- Audit report: [`docs/data_audit.md`](./docs/data_audit.md).
- Data dictionary: [`docs/data_dictionary.md`](./docs/data_dictionary.md).

## Phase 2 — database & backend foundation

- PostgreSQL 16 via `docker-compose.yml` (credentials from `.env`).
- SQLAlchemy 2.x models + Psycopg 3: customers, products, orders, order_items,
  shipments, shipment_events, suppliers, warehouses, inventory_records,
  risk_assessments, alerts.
- Alembic migrations: `alembic/versions/4118a02ba944_initial_schema.py`.
- Connection/session management: `app/db/session.py`; settings:
  `app/core/config.py`.
- FastAPI app: `app/main.py` with `GET /health` and `GET /health/db`.
- Schema & relationship docs: [`docs/database.md`](./docs/database.md).
- Tests: `tests/unit` + `tests/integration` (isolated `supplychainiq_test` DB).

## Phase 3 — ingestion, shipment APIs & event processing

**Historical ingestion.** Reads `data/raw/DataCoSupplyChainDataset.csv` (Latin-1)
in configurable batches, validates and cleans each record, excludes PII columns
(email, password, names, street/zip), and upserts customers, products, orders,
order items and shipments on their source keys. Re-running the pipeline is
idempotent and inserts no duplicate records. See
[`Docs/ingestion.md`](./Docs/ingestion.md).

**Shipment & order APIs.** Paginated `GET /api/v1/shipments` with filters
(`status`, `risk`, `delivery_status`, `order_id`, `source_order_id`), plus
`GET /api/v1/shipments/{id}`, `GET /api/v1/shipments/{id}/events`, and
`GET /api/v1/orders/{id}`. Responses use validated Pydantic schemas and never
expose customer PII. See [`Docs/api.md`](./Docs/api.md).

**Event ingestion & simulator.** `POST /api/v1/events` appends to an append-only
history, ignores duplicate `event_id`s, stores event time separately from
ingestion time, treats `delivered` as terminal, and ignores late-arriving events
that would regress status. The deterministic simulator labels events
`source_type=simulator` and generates created → picked_up → in_transit →
[delay_reported] → out_for_delivery → delivered with reproducible IDs. See
[`Docs/events.md`](./Docs/events.md).

**Weather (Open-Meteo).** Retrieves current or forecast weather only for
explicitly supplied coordinates (DataCo locations are not treated as shipment
GPS), retries transient failures, and stores readings as external data with
observation/forecast/retrieval timestamps and provenance. Disabled by default via
`WEATHER_API_ENABLED`. See [`Docs/weather.md`](./Docs/weather.md).

### Run Phase 3

```powershell
# Ingest the historical dataset (idempotent; safe to re-run)
python -m pipelines.ingestion.run
python -m pipelines.ingestion.run --limit 5000 --batch-size 5000

# Generate deterministic lifecycle events for existing shipments
python -m event_simulator.run --limit 5 --seed 42

# Optional: fetch weather for explicit coordinates
$env:WEATHER_API_ENABLED="true"
python scripts/fetch_weather.py --location "Singapore Port (explicit)" --lat 1.2644 --lon 103.8400
```

Run the full test suite with `pytest` — see [Run the tests](#run-the-tests) for
the database requirements.

## Phase 4 — monitoring, risk index & alerts

**Monitoring.** Evaluates operational shipments only (non-terminal **and**
`data_origin != historical`); historical DataCo rows are never treated as
operational, so they cannot produce false overdue alerts. Rules (all thresholds
in hours): overdue, inactivity, explicit delay. Conditions are tracked in
`monitoring_states`, so an alert is created only after a condition clears and
reoccurs — resolving while it is still active does not re-trigger. Active demos
use clearly labelled `data_origin=simulated` fixtures. See
[`Docs/monitoring.md`](./Docs/monitoring.md).

**Heuristic risk index.** Deterministic 0–100 index (**not** a probability) with
versioned factors split into operational signals and exposure/context factors.
Missing core data yields `insufficient_data` with a NULL score (never "low").
No ML; `Late_delivery_risk`/`actual_days`/`delivery_status` are never used. See
[`Docs/risk.md`](./Docs/risk.md).

**Alerts & APIs.** `GET /api/v1/alerts`, `GET /api/v1/alerts/{id}`,
`PATCH /api/v1/alerts/{id}` (acknowledge/resolve), `GET /api/v1/risks/latest`,
`GET /api/v1/shipments/{id}/risk`. Alerts carry rule, evidence and provenance
(simulated data is labelled); no customer PII.

### Run Phase 4

```powershell
# Labelled simulated fixtures with valid schedules (historical rows untouched)
python scripts/seed_simulated_shipments.py --scenario overdue --count 2 --prefix demo
python scripts/seed_simulated_shipments.py --scenario inactive --count 1 --prefix demo-inactive

# Evaluate operational shipments (alerts + risk index)
python scripts/run_monitoring.py
python scripts/run_monitoring.py --dry-run
```

## Phase 5 — machine-learning delay prediction

**Question:** at order placement, will the shipment be delivered later than
scheduled? The target is the final `Delivery Status == 'Late delivery'` (verified
equivalent to `actual_days > scheduled_days`); canceled shipments are excluded.
`Late_delivery_risk`, actual durations and final statuses are never features
(leakage-guarded).

**Model:** a reproducible scikit-learn pipeline with a chronological 70/15/15
split by `order_datetime`; a class-balanced logistic-regression baseline is
compared with a random forest, selected on validation and reported on the
held-out test split (precision, recall, F1, ROC-AUC, PR-AUC, Brier, calibration
bins — not accuracy alone). Metadata records features, leakage exclusions,
splits, metrics, library versions, seed and the artifact checksum. See
[`Docs/delay_prediction.md`](./Docs/delay_prediction.md).

**Prediction:** `POST /api/v1/predictions/delay` (validated input; returns
probability, threshold, model version, and the observed outcome separately from
the prediction) and `GET /api/v1/model/info`. If the artifact is unavailable the
endpoint returns `503`; Phase 4 rule-based monitoring and risk scoring are
unaffected.

### Run Phase 5

```powershell
# Train/evaluate (writes the artifact + metadata under ml/artifacts/)
python -m ml.training.train

# Serve predictions
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# POST /api/v1/predictions/delay  {"shipment_id": 1}
# GET  /api/v1/model/info
```

## Phase 6 — control tower frontend & Power BI reporting

**Control tower.** A dependency-free single-page app is served by FastAPI at
`/dashboard/` using the approved visual identity: midnight-navy gradients, teal
accents, white serif display headings, muted-blue secondary text and white/light
data surfaces (reference: `Docs/design-reference.png`). Pages: **Overview**,
**Shipments** (search/filter/sort/pagination + detail timeline), **Risk &
Predictions** (heuristic risk index and delay model, predicted vs observed),
**Alerts** (evidence, acknowledge/resolve), **Data Health** (provenance,
freshness, model availability) and **Methodology**. Custom SVG charts with
tooltips, loading skeletons, empty/error/stale/partial states, keyboard and
responsive support. See [`Docs/frontend.md`](./Docs/frontend.md).

**Reporting.** Six read-only SQL views (`vw_shipment_overview`,
`vw_delivery_performance`, `vw_region_performance`,
`vw_risk_assessment_latest`, `vw_active_alerts`, `vw_data_health`) back both the
dashboard API and Power BI. KPI definitions and reconciliation rules are in
[`Docs/reporting.md`](./Docs/reporting.md). Supplier/inventory reporting is
intentionally absent because the dataset has no supporting data.

### Run Phase 6

```powershell
docker compose up -d db
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000/dashboard/
```

## Dataset

**DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS** (Constante, Silva &
Pereira, 2019) — Mendeley Data, DOI `10.17632/8gx2fvg2k6.3`, licensed
**CC BY 4.0**.

- 180,519 rows × 53 columns, Latin-1 encoded, 2015–2018.
- Full dataset is **not committed** (≈91.5 MB) — it lives in `data/raw/`
  (git-ignored). Download link and checksum are in
  [`docs/data_audit.md`](./docs/data_audit.md).
- A 150-row sample with PII-like columns removed is committed in
  `data/sample/` with attribution.

## Setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
# edit .env (or keep local placeholders); confirm POSTGRES_PORT and DATABASE_URL match
```

### Start PostgreSQL and apply migrations

```powershell
docker compose up -d db
docker compose ps                 # wait for "healthy"
python -m alembic upgrade head
```

### Run the API

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# GET http://127.0.0.1:8000/health
# GET http://127.0.0.1:8000/health/db
# GET http://127.0.0.1:8000/api/v1/shipments
# Control tower: http://127.0.0.1:8000/dashboard/
# OpenAPI docs: http://127.0.0.1:8000/docs
```

## Run the dataset audit

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\audit_dataset.py data\raw --json audit_report.json
```

Place the downloaded `DataCoSupplyChainDataset.csv` in `data/raw/` first
(official download link in `docs/data_audit.md`).

## Run the tests

```powershell
.\.venv\Scripts\Activate.ps1
pytest
```

Unit tests need no database. Integration tests require PostgreSQL to be running
(`docker compose up -d db`); they use an isolated `supplychainiq_test` database
and roll back every test. The dataset-audit tests use small temporary CSVs and
need no network access.

## Repository layout

```text
app/            # FastAPI app, config, db models/session, services, API routes
alembic/        # database migrations
pipelines/      # ingestion / validation / transformations
  validation/   # dataset audit (Phase 1)
  ingestion/    # DataCo ingestion pipeline (Phase 3)
event_simulator/# shipment event simulator (Phase 3)
ml/             # features / training / evaluation / artifacts (Phase 5)
sql/            # schema / reporting views (later phases)
dashboards/     # dependency-free control-tower SPA (dashboards/web, Phase 6)
data/raw        # raw datasets (git-ignored)
data/processed  # processed data (git-ignored)
data/sample     # committed sample fixture
scripts/        # CLI tools (audit, sample generation, weather, monitoring, fixtures)
tests/          # unit / integration / end-to-end
docs/           # PRD, docs, audit, dictionary, database, ingestion, api, events, weather, monitoring, risk, delay_prediction, frontend, reporting
docker-compose.yml  # local PostgreSQL 16
```

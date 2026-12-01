# SupplyChainIQ

Real-Time Supply Chain Disruption & Risk Intelligence Platform.

SupplyChainIQ is a reproducible local demo that turns historical supply-chain
data into operational visibility: it validates and ingests DataCo records,
tracks shipment events, computes an explainable rule-based risk index, raises
lifecycle-managed alerts, evaluates a delay-prediction model, and serves a
control-tower dashboard plus SQL reporting views.

---

## Problem and goals

Supply-chain teams need one place to see delivery performance, operational
exceptions, shipment timelines, model estimates and data quality without
confusing historical facts with simulated or predicted values.

This project demonstrates:

- reproducible historical-data ingestion with provenance and PII exclusion;
- traceable shipment/event APIs and a deterministic simulator;
- monitoring, explainable risk scoring and alert lifecycle management;
- a leakage-audited ML delay-prediction baseline;
- a dependency-free control tower with real API data;
- SQL reporting views with documented KPI definitions.

## Phase status

| Phase | Status |
|---|---|
| **1 — Project setup & dataset audit** | ✅ Implemented |
| **2 — Database & backend foundation** | ✅ Implemented |
| **3 — Ingestion, shipment APIs & event processing** | ✅ Implemented |
| **4 — Monitoring, risk scoring & alerts** | ✅ Implemented |
| **5 — ML delay prediction** | ✅ Implemented |
| **6 — Control tower & SQL reporting** | ✅ Implemented |
| **7 — Testing, deployment & demo** | ✅ Implemented locally; hosted demo and release tag pending review |

## Features

- **Data audit and ingestion:** DataCo audit, Latin-1 ingestion, PII exclusion,
  idempotent source-key upserts, ingestion-run and data-quality tracking.
- **Operational APIs:** paginated/searchable/sortable shipments, orders,
  append-only shipment events, risk assessments and alerts.
- **Monitoring:** operational-only overdue/inactivity/delay rules, state tracking
  so resolved-but-persisting conditions do not re-alert, alert
  acknowledge/resolve lifecycle.
- **Risk index:** deterministic 0–100 heuristic index, never presented as an ML
  probability; missing core inputs yield `insufficient_data`.
- **Delay prediction:** chronological train/validation/test split, leakage
  guards, logistic-regression baseline versus random forest, held-out metrics,
  explicit unavailable state when the artifact is missing.
- **Control tower:** Overview, Shipments, Shipment detail, Risk & Predictions,
  Alerts, Data Health and Methodology pages, with loading/empty/error/stale/
  partial states and responsive layouts.
- **Reporting:** six read-only SQL views shared by the dashboard API and Power BI.
- **Deployment:** local virtual-environment workflow and an optional
  Docker Compose API + PostgreSQL runtime without auto-reload.

## Architecture

```text
Browser
  |
  v
FastAPI (app.main:app)
  |-- /api/v1/*             REST API + OpenAPI /docs
  |-- /dashboard/           static dependency-free SPA
  |
  +--> PostgreSQL 16        operational data + reporting views
  |
  +--> ML artifact          optional joblib delay model
  |
  +--> Open-Meteo           optional external weather context
  |
  +--> event_simulator      optional labelled demo events
```

The SPA and API are same-origin. Data provenance is explicit throughout:
historical DataCo records, simulated fixtures, external weather and model
predictions are labelled separately.

## Tech stack and rationale

| Layer | Choice | Why |
|---|---|---|
| Data | pandas, Python 3.12 | Auditable CSV ingestion and feature engineering |
| Database | PostgreSQL 16 + SQLAlchemy 2.x + Psycopg 3 + Alembic | Reliable relational model, versioned migrations and reporting views |
| API | FastAPI + Pydantic | Typed validation, OpenAPI docs and fast local iteration |
| Frontend | Vanilla HTML/CSS/JS | No build step or external framework/CDN; easy reproducible demo |
| ML | scikit-learn + joblib | Reproducible baseline/candidate comparison and versioned artifact |
| Tests | pytest + FastAPI TestClient | Unit and isolated-PostgreSQL integration coverage |
| Runtime | Docker Compose + Uvicorn | Persistent local DB and optional no-reload API container |

## Dataset, licence and provenance

**DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS** — Constante, Silva &
Pereira (2019), Mendeley Data, DOI
[`10.17632/8gx2fvg2k6.3`](https://doi.org/10.17632/8gx2fvg2k6.3), licensed
**CC BY 4.0**.

- 180,519 rows × 53 columns, Latin-1, covering 2015–2018.
- The full dataset is **not committed**; place it at
  `data/raw/DataCoSupplyChainDataset.csv`.
- Official link, checksum and audit evidence: [`Docs/data_audit.md`](./Docs/data_audit.md).
- A 150-row, PII-reduced sample is committed in `data/sample/` with attribution.
- Model artifacts are generated locally and git-ignored; their metadata records
  the checksum and evaluation split.

## Repository layout

```text
app/                 FastAPI app, config, DB models/session, services, API routes
alembic/             schema and reporting-view migrations
pipelines/           dataset audit and DataCo ingestion
event_simulator/     deterministic labelled event simulator
ml/                  feature engineering, training and git-ignored artifacts
dashboards/web/      dependency-free control-tower SPA
data/                raw/processed (git-ignored) and licensed sample fixture
scripts/             audit, weather, monitoring and simulated-fixture CLIs
tests/               unit + isolated-PostgreSQL integration tests
Docs/                design, data, API, monitoring, ML, frontend and deployment docs
Dockerfile           non-reload API image
.dockerignore        keeps secrets, raw data, tests and artifacts out of the image
docker-compose.yml   PostgreSQL + optional API container
```

## Prerequisites

- Python 3.12
- Git
- Docker Desktop with Docker Compose v2
- PowerShell or equivalent shell
- Optional: Power BI Desktop for the reporting views

## Quick start — local demo

Run from the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Start PostgreSQL and apply migrations:

```powershell
docker compose up -d db
docker compose ps                 # wait for healthy
python -m alembic upgrade head
python -m alembic current
```

Load the historical dataset (download details in `Docs/data_audit.md`):

```powershell
python scripts/audit_dataset.py data/raw --json audit_report.json
python -m pipelines.ingestion.run
```

Optional demo fixtures, monitoring and model:

```powershell
python scripts/seed_simulated_shipments.py --scenario overdue --count 2 --prefix demo
python scripts/run_monitoring.py
python -m event_simulator.run --limit 5 --seed 42
python -m ml.training.train
```

Start the API without development reload:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open:

- Control tower: <http://127.0.0.1:8000/dashboard/>
- API docs: <http://127.0.0.1:8000/docs>
- Liveness: <http://127.0.0.1:8000/health>
- Database readiness: <http://127.0.0.1:8000/health/db>

For development only, add `--reload`.

## Quick start — Docker demo

```powershell
Copy-Item .env.example .env
docker compose build api
docker compose up -d db
docker compose run --rm api python -m alembic upgrade head
docker compose up -d api
docker compose ps
```

Open <http://127.0.0.1:8000/dashboard/>. The API container uses
`db:5432` internally; the host database remains on port 5433. Run ingestion and
the simulator from the host virtual environment. `./ml/artifacts` is mounted
read-only; if it is absent, the API still starts and prediction reports
unavailable. See [`Docs/deployment.md`](./Docs/deployment.md) for logs, backups,
restore and teardown.

## Environment variables

`Copy-Item .env.example .env`; never commit `.env`. Key variables:

| Variable | Local value / purpose |
|---|---|
| `POSTGRES_PORT` | Host DB port, default `5433` |
| `DATABASE_URL` | Host SQLAlchemy URL, matching `POSTGRES_PORT` |
| `TEST_DATABASE_URL` | Isolated `supplychainiq_test` database |
| `API_PORT` | Host API/control-tower port, default `8000` |
| `WEATHER_API_ENABLED` | Open-Meteo integration, disabled by default |
| `MODEL_PATH`, `MODEL_METADATA_PATH` | Optional model artifact/metadata |
| `PREDICTION_THRESHOLD` | Model threshold |
| `MONITORING_*` | Alert thresholds, all in hours |

The full reference is in `.env.example` and
[`Docs/deployment.md`](./Docs/deployment.md).

## Database migrations, ingestion and reporting

```powershell
python -m alembic upgrade head
python -m pipelines.ingestion.run
python -m alembic current
```

The six reporting views are created by the Phase 6 Alembic migration and back
both `/api/v1/dashboard/*` and Power BI:
`vw_shipment_overview`, `vw_delivery_performance`, `vw_region_performance`,
`vw_risk_assessment_latest`, `vw_active_alerts`, `vw_data_health`.

KPI definitions and reconciliation: [`Docs/reporting.md`](./Docs/reporting.md).
No Power BI `.pbix` is committed; the views and connection instructions are the
deliverable foundation, and Power BI-side reconciliation remains unverified.

## ML evaluation summary

Target: final `Delivery Status == 'Late delivery'` at order placement; canceled
shipments are excluded and post-outcome fields are leakage-guarded.

Chronological held-out test split (n = 9,436), selected random forest:

| Metric | Value |
|---|---|
| Precision | 89.7% |
| Recall | 58.7% |
| F1 | 71.0% |
| ROC-AUC | 77.9% |
| PR-AUC | 85.9% |
| Brier score | 0.1778 |

The model is an uncalibrated estimate, not an observed outcome. Full target,
feature-availability and leakage details: [`Docs/delay_prediction.md`](./Docs/delay_prediction.md).

## Demo runbook

1. Start PostgreSQL, apply migrations and ensure historical data is ingested.
2. Start the API without `--reload`; open `/dashboard/`.
3. Explain the “Historical + simulated” scope and provenance labels.
4. Show Overview KPIs, trend and regional performance.
5. Search/filter/sort the Shipments register; open a shipment timeline.
6. Open Risk & Predictions; distinguish the heuristic risk index from the
   held-out ML estimate.
7. Run a prediction if the artifact exists; otherwise show the unavailable state
   and rule-based fallback.
8. Open Alerts, inspect evidence, acknowledge/resolve an alert.
9. Open Data Health and Methodology; explain freshness, ingestion quality,
   definitions and limitations.
10. Optionally run the simulator and show a labelled simulated event.
11. Stop the simulator/API; `docker compose down` preserves the local DB volume.

Supplier performance is intentionally absent because the dataset has no
supplier, warehouse or inventory data. No live carrier/GPS tracking is claimed.

## Tests

```powershell
pytest
```

Latest local run: **154 passed** (1 Starlette/httpx deprecation warning) in
20.20 seconds. Unit tests need no database; integration tests require
PostgreSQL and use an isolated test database that is rebuilt from migrations and
rolled back per test.

The Phase 7 demo-journey test
(`tests/integration/test_demo_workflow.py`) covers overview KPIs, search,
shipment detail/events, risk, alert acknowledge/resolve, Data Health and model
info in one API-level journey.

Docker deployment was smoke-tested with `/health`, `/health/db`,
`/dashboard/`, `/api/v1/dashboard/overview`, `/api/v1/model/info` and a
successful `POST /api/v1/predictions/delay`.

## Security and known limitations

- Local/restricted demo only: **no authentication, authorization or rate
  limiting**. Do not expose it publicly without adding them.
- `.env`, raw datasets and model artifacts are git-ignored and excluded from the
  Docker image; `.env.example` contains placeholders only.
- Static 2015–2018 snapshot; no live feed, supplier/warehouse/inventory data, GPS
  or carrier tracking.
- No committed Power BI `.pbix`; SQL views and connection/KPI documentation are
  provided, but Power BI reconciliation is unverified.
- ML probabilities may be uncalibrated; held-out metrics and limitations are
  recorded with the artifact.
- Alert PATCH concurrency is not row-locked; the model-info availability check
  verifies file presence, not loadability/checksum.
- No hosted demo, structured request IDs, rate limiting or external log
  aggregation.
- The Phase 7 tag `v1.0.0-demo` is pending review and commit.

## Documentation

- [Phase roadmap](./Docs/phase_distribution.md)
- [Architecture](./Docs/architecture.md)
- [Dataset audit](./Docs/data_audit.md) and [dictionary](./Docs/data_dictionary.md)
- [Database](./Docs/database.md) and [API](./Docs/api.md)
- [Ingestion](./Docs/ingestion.md), [events](./Docs/events.md), [weather](./Docs/weather.md)
- [Monitoring](./Docs/monitoring.md) and [risk index](./Docs/risk.md)
- [Delay prediction](./Docs/delay_prediction.md)
- [Control tower](./Docs/frontend.md) and [reporting](./Docs/reporting.md)
- [Deployment and operations](./Docs/deployment.md)
- Visual reference: [`Docs/design-reference.png`](./Docs/design-reference.png)

## Release

The reviewed Phase 7 implementation is ready to commit after approval. The
roadmap’s `v1.0.0-demo` tag should be created only after that commit and review;
nothing is tagged or pushed by the current working tree.

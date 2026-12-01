# SupplyChainIQ — Deployment & Operations Guide

- **Status:** Phase 7 local demo implementation
- **Runtime:** FastAPI + dependency-free control-tower SPA + PostgreSQL 16
- **Primary local target:** Windows 11 with Docker Desktop and Python 3.12
- **Deployment principle:** reproducible local demo first. A hosted deployment is optional and is not part of this implementation.

---

## 1. Deployment architecture

```text
Browser
  |
  v
FastAPI (app.main:app)
  |-- /api/v1/*              REST API + OpenAPI at /docs
  |-- /dashboard/            static control-tower SPA (dashboards/web)
  |
  +--> PostgreSQL 16         persistent operational and reporting data
  |
  +--> ml/artifacts/*.joblib optional delay model (git-ignored)
  |
  +--> Open-Meteo            optional external weather context
  |
  +--> event_simulator       optional labelled demo event process
```

The API is single-origin: the SPA calls `/api/v1` relative URLs, so no
frontend API URL or CORS configuration is required for the local demo.

## 2. Prerequisites

- Python 3.12
- Git
- Docker Desktop with Docker Compose v2
- PowerShell (commands below) or an equivalent shell
- Optional: Power BI Desktop for the reporting views

```powershell
python --version
git --version
docker --version
docker compose version
```

## 3. Runtime files

| Path | Purpose |
|---|---|
| `Dockerfile` | Non-reload API image running Uvicorn as a non-root user |
| `docker-compose.yml` | PostgreSQL with a named volume plus the optional API container |
| `.dockerignore` | Keeps `.env`, raw data, tests and model artifacts out of the image |
| `requirements.txt` | Pinned Python dependencies |
| `alembic/` + `alembic.ini` | Versioned schema and reporting-view migrations |
| `ml/artifacts/` | Git-ignored model artifact and metadata |
| `data/raw/` | Git-ignored DataCo source dataset |
| `dashboards/web/` | SPA assets served at `/dashboard/` |

## 4. Environment configuration

Copy `.env.example` to `.env` and edit local values:

```powershell
Copy-Item .env.example .env
```

Never commit `.env`. The example password is a local placeholder only.

| Variable | Purpose |
|---|---|
| `APP_ENV`, `APP_NAME`, `LOG_LEVEL` | Application metadata and logging level |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Compose database credentials |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Host-side database address; this repository uses **5433** |
| `API_PORT` | Host port for the API/control-tower container (default `8000`) |
| `DATABASE_URL` | SQLAlchemy URL used by the API/Alembic on the host |
| `TEST_DATABASE_URL` | Isolated integration-test database on the same server |
| `WEATHER_API_ENABLED` | Open-Meteo integration, disabled by default |
| `MODEL_PATH`, `MODEL_METADATA_PATH` | Optional model artifact and metadata paths |
| `PREDICTION_THRESHOLD` | Model decision threshold |
| `MONITORING_*` | Monitoring thresholds, all in hours |
| `INGESTION_BATCH_SIZE` | DataCo ingestion batch size |

The Docker API service overrides the database host to `db:5432` internally and
uses the same `POSTGRES_*` credentials. If a password contains URL-reserved
characters, URL-encode it in `DATABASE_URL` or use a simple local demo password.

## 5. Local demo with Python virtual environment

Run from the repository root.

### 5.1 Install and configure

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env if your Docker/PostgreSQL port or password differs.
```

### 5.2 Start PostgreSQL and migrate

```powershell
docker compose up -d db
docker compose ps          # wait for healthy
python -m alembic upgrade head
python -m alembic current  # should show the Phase 6 view migration as head
```

The `supplychainiq_pgdata` named volume preserves local data across restarts.

### 5.3 Load the historical dataset

The full DataCo CSV is **not committed**. Download it using the source/checksum
details in [`data_audit.md`](./data_audit.md) and place it at:

```text
data/raw/DataCoSupplyChainDataset.csv
```

Then audit and ingest:

```powershell
python scripts/audit_dataset.py data/raw --json audit_report.json
python -m pipelines.ingestion.run
```

Ingestion is idempotent. A second run should insert/skip without duplicating
shipments or order lines.

### 5.4 Optional demo fixtures and model

```powershell
# Labelled simulated fixtures for operational demos
python scripts/seed_simulated_shipments.py --scenario overdue --count 2 --prefix demo
python scripts/seed_simulated_shipments.py --scenario inactive --count 1 --prefix demo-inactive

# Rule-based risk assessments and alerts
python scripts/run_monitoring.py

# Optional ML artifact (not committed; prediction reports unavailable without it)
python -m ml.training.train

# Optional deterministic simulator
python -m event_simulator.run --limit 5 --seed 42
```

### 5.5 Start the API/control tower without auto-reload

For demos and deployment, do **not** use `--reload`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

During development only, `--reload` is acceptable.

Open:

- Control tower: <http://127.0.0.1:8000/dashboard/>
- API docs: <http://127.0.0.1:8000/docs>
- Liveness: <http://127.0.0.1:8000/health>
- Database readiness: <http://127.0.0.1:8000/health/db>

## 6. Docker demo

The Compose stack contains PostgreSQL and an optional API container. The API
image runs Uvicorn without auto-reload and serves both the API and `/dashboard/`.

```powershell
Copy-Item .env.example .env
docker compose build api
docker compose up -d db
docker compose run --rm api python -m alembic upgrade head
docker compose up -d api
docker compose ps
```

Open <http://127.0.0.1:8000/dashboard/>.

Notes:

- Run ingestion and simulator commands from the host virtual environment; the
  API image is intentionally runtime-only and does not contain raw data.
- The host database port remains `${POSTGRES_PORT}` (5433 by default). The API
  container uses `db:5432` internally.
- `./ml/artifacts` is mounted read-only. If no model artifact exists, the API
  starts and rule-based monitoring remains available; prediction returns 503.
- Logs: `docker compose logs -f api`.
- Stop the API with `docker compose stop api`; stop both with `docker compose down`.
  `docker compose down -v` deletes the database volume.
- The API image excludes `.env`, `data/`, `tests/` and `ml/artifacts/` through
  `.dockerignore`.

## 7. Database migrations, persistence and backup

Apply migrations as an explicit step; the API does not create tables at startup.

```powershell
python -m alembic upgrade head       # host runtime
python -m alembic current
```

For the Docker runtime:

```powershell
docker compose run --rm api python -m alembic upgrade head
```

Backup the local demo database (use `cmd.exe` for redirection; Windows
PowerShell 5.1 can write UTF-16 with `>`):

```powershell
cmd /c "docker compose exec -T db pg_dump -U supplychainiq -d supplychainiq > backup.sql"
```

Restore only into the intended database:

```powershell
cmd /c "docker compose exec -T db psql -U supplychainiq -d supplychainiq < backup.sql"
```

Adjust the user/database names if `.env` differs. Test a restore before relying
on it. `docker compose down` preserves the volume; `down -v` deletes it.

## 8. Model artifact handling

- Train with `python -m ml.training.train`; artifacts and metadata are written
  under `ml/artifacts/` and are git-ignored.
- Metadata records the model version, features, split, metrics, seed, library
  versions and artifact checksum.
- The API does not retrain at startup.
- A missing/incompatible artifact is handled gracefully: `/api/v1/model/info`
  reports availability and prediction returns 503, while Phase 4 monitoring and
  risk scoring still work.
- Do not commit large or restricted artifacts. In Docker, the host artifacts
  directory is mounted read-only.

## 9. Optional services and failure behavior

| Dependency | Failure behavior |
|---|---|
| PostgreSQL | `/health` remains a liveness check; `/health/db` returns 503 with a safe message |
| Weather/Open-Meteo | Disabled by default; transient failures are retried; monitoring and dashboard do not depend on it |
| ML artifact | Prediction unavailable (503); rule-based risk, alerts, shipments and reporting continue |
| Simulator | Optional process; does not run automatically and never rewrites historical source dates |

## 10. Operational checks and logging

- `GET /health` — process liveness.
- `GET /health/db` — database reachability, without credentials.
- `GET /docs` — OpenAPI documentation.
- `GET /dashboard/` — control tower.
- Uvicorn/FastAPI logs show requests and startup errors; no database URL or
  credentials are logged by the application.
- The project does not yet add structured request/correlation IDs or external
  log aggregation. This is a documented limitation, not a hidden feature.

## 11. Security, CORS, HTTPS and hosting

This implementation is a **local/restricted demo**, not a secure multi-user
service.

- `.env` is excluded from Git and Docker builds; `.env.example` contains only
  placeholders.
- No authentication/authorization is implemented. Do not expose the API or alert
  mutation endpoints publicly without adding them.
- Local frontend and API are same-origin, so no CORS policy is needed.
- If hosted, add exact-origin CORS, HTTPS/TLS, authentication, rate limiting,
  restricted database network access, secret-manager configuration, managed
  backups, and structured logs. Do not run `--reload` in a hosted environment.
- Raw DataCo data and model artifacts remain git-ignored; check dataset/model
  redistribution permissions before publishing anything derived from them.

## 12. Tests and deployment smoke checks

```powershell
pytest
```

Integration tests require PostgreSQL on the configured test database. The test
suite creates/rebuilds `supplychainiq_test`, then rolls back each test.

Latest local Phase 7 run: **154 passed** in 20.20 seconds (1 Starlette/httpx
deprecation warning).

Key checks already covered by tests:

- ingestion transforms, idempotency and audit validation;
- shipment/order/event/alert/risk/dashboard APIs;
- risk and monitoring rules, alert lifecycle and recurrence;
- feature engineering, leakage guards and prediction unavailable behavior;
- weather parsing/retry failures and database health failure;
- API-level Phase 7 demo journey (`tests/integration/test_demo_workflow.py`);
- dashboard KPI reconciliation against SQL reporting views.

Docker smoke test used for this phase:

```powershell
docker compose build api
docker compose up -d db
docker compose run --rm api python -m alembic upgrade head
docker compose up -d api
# verified: /health, /health/db, /dashboard/, /api/v1/dashboard/overview,
#           /api/v1/model/info, POST /api/v1/predictions/delay
docker compose stop api
```

## 13. Demo runbook

1. Start Docker Desktop, then `docker compose up -d db` and wait for healthy.
2. Apply migrations and ensure the historical dataset is ingested.
3. Start the API without `--reload`; open `/dashboard/`.
4. Explain the data-mode label and the difference between historical, simulated,
   external and predicted data.
5. Show the Overview KPIs and regional performance; note that delivery rates use
   historical observed outcomes only.
6. Filter the Shipments register by late delivery or status; show search/sort.
7. Open a shipment, inspect the observed record and event timeline.
8. Open Risk & Predictions; explain the heuristic risk index and held-out model
   metrics separately.
9. If the model artifact exists, run an on-demand prediction; otherwise show the
   documented unavailable state and rule-based fallback.
10. Open Alerts, inspect evidence, acknowledge/resolve an alert.
11. Open Data Health; explain freshness, ingestion quality and provenance.
12. Open Methodology; explain KPI definitions, target definition and limitations.
13. Optionally run the simulator and show a labelled simulated event.
14. Stop the simulator/API. `docker compose down` preserves the database volume.

Supplier performance is intentionally absent because the dataset has no
supplier/warehouse/inventory data.

## 14. Known limitations and future work

- Static 2015–2018 DataCo snapshot; no live carrier or GPS feed.
- No supplier, warehouse or inventory reporting.
- No authentication or public hosted deployment.
- No committed Power BI `.pbix`; six reporting views and connection/KPI docs are
  provided in [`reporting.md`](./reporting.md), but Power BI-side reconciliation
  remains unverified.
- Model probabilities may be uncalibrated; metadata and held-out metrics are
  recorded with the artifact.
- Alert PATCH concurrency relies on the single-user local demo; no row locking.
- Model availability checks file presence; a corrupt artifact would be reported
  available until prediction attempts to load it.
- No structured request IDs, rate limiting or external log aggregation yet.

## 15. Release checklist

After review and approval:

```powershell
pytest
git status
git add ...
git commit -m "Implement Phase 7 testing, deployment and demo"
git tag -a v1.0.0-demo -m "SupplyChainIQ local demo release"
```

The Phase 7 release tag is **not created yet**; it should be added only after the
reviewed changes are committed and pushed.

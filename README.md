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
| 3 — Ingestion, shipment APIs & event processing | ⬜ Not started |
| 4 — Monitoring, risk scoring & alerts | ⬜ Not started |
| 5 — ML delay prediction | ⬜ Not started |
| 6 — Frontend & reporting | ⬜ Not started |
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
app/            # FastAPI app, config, db models/session (Phase 2)
alembic/        # database migrations (Phase 2)
pipelines/      # ingestion / validation / transformations
  validation/   # dataset audit (Phase 1)
event_simulator/# shipment event simulator (Phase 3)
ml/             # features / training / evaluation / artifacts (Phase 5)
sql/            # schema / reporting views (later phases)
dashboards/     # Power BI / Streamlit (Phase 6)
data/raw        # raw datasets (git-ignored)
data/processed  # processed data (git-ignored)
data/sample     # committed sample fixture
scripts/        # CLI tools (audit, sample generation)
tests/          # unit / integration / end-to-end
docs/           # PRD, architecture, tech stack, audit, dictionary, database
docker-compose.yml  # local PostgreSQL 16
```

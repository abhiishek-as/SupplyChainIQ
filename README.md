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
| 2 — Database & backend foundation | ⬜ Not started |
| 3 — Ingestion, shipment APIs & event processing | ⬜ Not started |
| 4 — Monitoring, risk scoring & alerts | ⬜ Not started |
| 5 — ML delay prediction | ⬜ Not started |
| 6 — Frontend & reporting | ⬜ Not started |
| 7 — Testing, deployment & demo | ⬜ Not started |

## Phase 1 — what exists now

- Initial project folder structure (`app/`, `pipelines/`, `ml/`, `sql/`,
  `data/`, `tests/`, `scripts/`, `dashboards/`, `event_simulator/`).
- Phase 1 only dependencies in `requirements.txt` (pandas, numpy,
  python-dotenv, pytest) — no database, API or ML packages yet.
- `.env.example` (committed), `.env` (local, git-ignored), `.gitignore`.
- Dataset audit script: `scripts/audit_dataset.py` (read-only).
- Sample-fixture generator: `scripts/make_sample_fixture.py`.
- Audit report: [`docs/data_audit.md`](./docs/data_audit.md).
- Data dictionary: [`docs/data_dictionary.md`](./docs/data_dictionary.md).
- Unit tests: `tests/unit/test_dataset_audit.py`.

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

Tests use small temporary CSV files and never require the real dataset or
network access.

## Repository layout

```text
app/            # FastAPI app (Phase 2+)
pipelines/      # ingestion / validation / transformations
  validation/   # dataset audit (Phase 1)
event_simulator/# shipment event simulator (Phase 3)
ml/             # features / training / evaluation / artifacts (Phase 5)
sql/            # schema / migrations / reporting views (Phase 2+)
dashboards/     # Power BI / Streamlit (Phase 6)
data/raw        # raw datasets (git-ignored)
data/processed  # processed data (git-ignored)
data/sample     # committed sample fixture
scripts/        # CLI tools (audit, sample generation)
tests/          # unit / integration / end-to-end
docs/           # PRD, architecture, tech stack, audit, dictionary
```

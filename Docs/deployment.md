# SupplyChainIQ — Deployment & Operations Guide

**Document:** `deployment.md`  
**Product:** SupplyChainIQ — Real-Time Supply Chain Disruption & Risk Intelligence Platform  
**Status:** MVP deployment plan  
**Primary development environment:** Windows 11, VS Code, Python 3.12  
**Deployment principle:** start with a reproducible local deployment, then add a hosted demo only after the end-to-end workflow is stable.

---

## 1. Purpose

This document defines how to configure, run, test, package, and deploy SupplyChainIQ across development, demonstration, and optional hosted environments.

The first milestone is a reliable local application that can be started from a clean clone using documented commands. Cloud hosting is a later step, not a prerequisite for a working project.

## 2. Deployment goals

- Reproducible setup on a developer's Windows machine.
- Consistent Python and PostgreSQL dependencies.
- Separate configuration from source code.
- Persistent database storage during local development.
- Health checks for the API and database.
- Repeatable database migrations and data ingestion.
- Clear handling of model artifacts and sample data.
- A deployment path that can be demonstrated to evaluators.
- No credentials, personal data, or large raw datasets committed to Git.

## 3. Environments

| Environment | Purpose | Data | Deployment target |
|---|---|---|---|
| Local development | Coding and debugging | Small sample / development data | Windows + VS Code + Docker |
| Demo | Reproducible project presentation | Audited historical data + labeled simulation | Local machine or hosted app |
| Production-like (optional) | Demonstrate hosted architecture | Controlled dataset and configured services | Cloud platform |

Do not describe the demo as production-ready unless authentication, authorization, monitoring, backups, security, and operational procedures have actually been implemented.

## 4. MVP deployment architecture

The initial deployment should be intentionally simple:

```text
Developer / Demo User
        |
        v
Frontend (Streamlit or separate web frontend)
        |
        v
FastAPI application
        |
        +------> PostgreSQL
        |
        +------> ML model artifacts
        |
        +------> Optional Open-Meteo API
        |
        +------> Event simulator (separate process)
```

Use Docker Compose for PostgreSQL first. The API and frontend can run directly from the Python virtual environment during early development. Containerize them after the application starts reliably.

### Core services

- **PostgreSQL:** persistent operational and analytical data.
- **FastAPI:** API and application services.
- **Frontend:** Streamlit or the frontend selected in `techstack.md`.
- **Simulator:** optional process that generates clearly labeled demonstration events.
- **ML artifacts:** versioned model files loaded by the prediction service.

Kafka, Airflow, TimescaleDB, Kubernetes, and multiple microservices are not required for the MVP.

## 5. Prerequisites

Install and verify:

- Windows 11 or another supported development OS.
- Python 3.12.
- Git.
- VS Code.
- Docker Desktop with Docker Compose.
- A terminal such as PowerShell.
- Power BI Desktop if using Power BI for reporting.

Check versions:

```powershell
python --version
git --version
docker --version
docker compose version
```

If Docker Desktop is used, make sure its engine is running before starting containers.

## 6. Repository and configuration

Recommended top-level structure (adapt to the actual repository):

```text
supplychainiq/
├── app/
├── pipelines/
├── event_simulator/
├── ml/
├── sql/
├── dashboards/
├── tests/
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
├── docs/
├── scripts/
├── .env.example
├── .gitignore
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

### 6.1 Environment variables

Create `.env.example` and commit it. Create a local `.env` from it and do not commit `.env`.

Example:

```dotenv
APP_ENV=development
APP_NAME=SupplyChainIQ
API_HOST=0.0.0.0
API_PORT=8000

POSTGRES_DB=supplychainiq
POSTGRES_USER=supplychainiq
POSTGRES_PASSWORD=replace_with_a_local_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

DATABASE_URL=postgresql+psycopg://supplychainiq:replace_with_a_local_password@localhost:5432/supplychainiq

WEATHER_API_ENABLED=false
WEATHER_API_BASE_URL=https://api.open-meteo.com

MODEL_PATH=ml/artifacts/delay_model.joblib
LOG_LEVEL=INFO
```

Important:
- Replace example passwords locally.
- Do not use the example password in a hosted environment.
- Keep `.env` out of Git.
- Avoid printing `DATABASE_URL` or other secrets in logs.
- Use a secret manager or platform environment variables for hosted deployments.
- Ensure the SQLAlchemy URL uses the driver installed by the project.

### 6.2 Suggested `.gitignore`

```gitignore
.env
.env.*
!.env.example

.venv/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/

.DS_Store
Thumbs.db

data/raw/*
data/processed/*
!data/sample/.gitkeep

ml/artifacts/*
!ml/artifacts/README.md

*.log
.coverage
htmlcov/
```

Review data and model licensing before deciding what can be committed. Do not ignore small, explicitly permitted sample fixtures needed by tests.

## 7. Local setup on Windows

Run commands from the repository root in PowerShell.

### Step 1 — Clone the repository

```powershell
git clone <YOUR_REPOSITORY_URL>
cd supplychainiq
```

Replace the placeholder with the real repository URL.

### Step 2 — Create and activate a virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
```

If PowerShell blocks activation, use a permitted local execution-policy adjustment or run the environment's Python executable directly. Do not disable system security controls globally just to activate a virtual environment.

### Step 3 — Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For a team project, pin and review dependency versions. Update the lock/dependency file after testing rather than installing arbitrary latest versions on every machine.

### Step 4 — Configure environment

```powershell
Copy-Item .env.example .env
```

Edit `.env` with local values. Confirm the database credentials match the Compose configuration.

### Step 5 — Start PostgreSQL

Use the `docker-compose.yml` in the repository. A minimal example is provided below.

```powershell
docker compose up -d db
docker compose ps
docker compose logs db
```

Wait for the database health check to pass before running migrations.

### Step 6 — Apply database migrations

Use the project's migration tool (recommended: Alembic):

```powershell
alembic upgrade head
```

Do not rely on manually creating tables in a GUI as the only setup method. Schema changes must be versioned and reproducible.

### Step 7 — Load or ingest data

Run the repository's documented ingestion command. For example:

```powershell
python -m pipelines.ingestion.run
```

This command is illustrative; implement and document the actual module path and arguments used by the project.

The ingestion pipeline should:
- Validate source files and expected columns.
- Record source name, version, license/provenance, and ingestion time.
- Report accepted and rejected row counts.
- Be safe to rerun, using stable keys and idempotent upserts where appropriate.
- Keep raw source data immutable where licensing and storage policy permit.
- Never silently replace missing values with fabricated values.

### Step 8 — Start the API

Example:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify:
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/docs`

The health endpoint should return application status and, where appropriate, a safe database connectivity result. It must not expose credentials or internal configuration.

### Step 9 — Start the frontend

For a Streamlit interface, an example command is:

```powershell
streamlit run dashboards/app.py
```

For a separate frontend, use the actual framework's documented development command. Configure its API base URL using environment-specific configuration, not hardcoded machine-specific addresses.

### Step 10 — Start the event simulator (optional)

Example:

```powershell
python -m event_simulator.run
```

The simulator should have an explicit start/stop mechanism, a configurable event rate, deterministic seed support for repeatable demos, and a visible simulation label in the UI.

Do not run the simulator automatically in every environment. It must not overwrite historical source records.

## 8. Docker Compose reference

This is a starting point for the PostgreSQL service. Adapt image versions, credentials, volume names, and health checks to the selected PostgreSQL version and project configuration.

```yaml
services:
  db:
    image: postgres:16
    container_name: supplychainiq-db
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-supplychainiq}
      POSTGRES_USER: ${POSTGRES_USER:-supplychainiq}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in .env}
    ports:
      - "5432:5432"
    volumes:
      - supplychainiq_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-supplychainiq} -d ${POSTGRES_DB:-supplychainiq}"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  supplychainiq_pgdata:
```

Notes:
- `postgres:16` is an example pin; choose and test the project version.
- The named volume preserves database files across container restarts.
- `docker compose down` stops and removes containers but preserves the named volume.
- `docker compose down -v` also deletes the volume and its data. Use only when intentionally resetting local data.
- Do not expose PostgreSQL publicly for a hosted deployment.

## 9. Containerizing the API (later MVP hardening)

Once the API works locally, add a Dockerfile. Example:

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY ml ./ml
COPY sql ./sql

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Adjust copied directories to match the actual runtime dependencies. If the API needs migrations, pipeline modules, or model files, include them deliberately. Do not copy the `.env` file into the image.

For a containerized API, the database host in the connection string is the Compose service name (for example, `db`), not `localhost`.

A later Compose configuration may add `api` and `frontend` services with:
- `depends_on` and database health conditions where supported.
- Separate environment configuration.
- Internal service networking.
- Health checks.
- Restart policies.
- Persistent volumes only where required.

## 10. Database lifecycle and migrations

- Use Alembic migrations for schema evolution.
- Run migrations as an explicit deployment step or a controlled one-off job.
- Back up data before destructive schema changes.
- Test both a fresh database install and an upgrade from the previous migration.
- Keep development seed data separate from real or licensed source data.
- Use database constraints and indexes for stable identifiers and common filters.
- Avoid automatic destructive schema creation at API startup.

Example commands:

```powershell
alembic revision --autogenerate -m "describe_schema_change"
alembic upgrade head
alembic current
alembic downgrade -1
```

Review autogenerated migrations before applying them. Downgrades may not restore data lost by a destructive migration.

## 11. Model artifact deployment

The prediction service should load a known model artifact and expose its metadata.

Record alongside each artifact:
- Model name and version
- Training dataset/source version
- Feature schema/version
- Training and validation date ranges
- Target definition
- Evaluation metrics
- Training code revision
- Artifact checksum

Deployment rules:
- Do not retrain the model on every API startup.
- Fail gracefully if the artifact is missing or incompatible.
- Keep rule-based monitoring available when ML is unavailable.
- Do not load untrusted serialized model files.
- Do not commit large or restricted artifacts without checking repository and dataset licensing.
- Make the model version visible in prediction responses and the UI.

## 12. Hosted demo deployment

A hosted deployment should be attempted only after local setup, migrations, ingestion, API, frontend, and tests all work.

### 12.1 Suggested service layout

| Component | Hosting requirement |
|---|---|
| Frontend | Static/web application hosting or app service |
| FastAPI | Python application/container hosting |
| PostgreSQL | Managed PostgreSQL with private or restricted network access |
| Model artifact | Packaged with service or stored in controlled object storage |
| Secrets | Hosting platform's secret/environment configuration |
| Logs | Platform logs plus structured application logs |

Choose providers based on current pricing, free-tier limitations, region availability, persistent storage, outbound network rules, and support for long-running processes. Do not assume a free tier will keep a worker or database running continuously.

### 12.2 Deployment sequence

1. Create the managed PostgreSQL instance.
2. Configure database credentials and network restrictions.
3. Apply migrations using a deployment job or controlled command.
4. Load a small, licensed demo dataset.
5. Deploy the FastAPI service.
6. Configure environment variables and secrets.
7. Verify health and database connectivity.
8. Deploy the frontend and configure its API URL.
9. Configure CORS for the exact frontend origin(s).
10. Run smoke tests against the hosted environment.
11. Confirm logs, backups, and restart behavior.
12. Enable the simulator only if the demo needs it and the host supports a persistent worker.

Do not expose a development server with auto-reload as a public production service.

### 12.3 CORS

Allow only the required frontend origins. Avoid wildcard origins when credentials or authenticated requests are involved. Keep CORS configuration in environment-specific settings.

### 12.4 HTTPS and domains

Use HTTPS for public deployments. Configure a custom domain only after the application is stable and the hosting platform supports managed certificates or a documented TLS setup.

## 13. Security checklist

Before exposing the application publicly:

- [ ] Secrets are stored outside source control.
- [ ] `.env` is excluded from Git and Docker build context.
- [ ] Database is not publicly accessible without strict controls.
- [ ] API input is validated using typed schemas.
- [ ] SQL is parameterized; no string-concatenated user input queries.
- [ ] CORS allows only known origins.
- [ ] Debug mode and API auto-reload are disabled.
- [ ] Dependency vulnerabilities are reviewed.
- [ ] Upload endpoints enforce size/type limits if implemented.
- [ ] Logs do not contain credentials, tokens, or sensitive row data.
- [ ] Authentication and authorization are implemented if user-specific data/actions are exposed.
- [ ] Rate limiting and abuse protection are considered for public endpoints.
- [ ] Backups and restore procedures are documented.
- [ ] Data source licenses and redistribution rights are respected.

If authentication is not implemented, state clearly that the hosted instance is a restricted demo, not a secure multi-user service.

## 14. Observability and operational checks

### Application logs
Use structured logs with:
- Timestamp
- Severity
- Service/module
- Request or correlation ID
- Operation name
- Outcome and duration

Avoid logging secrets or full sensitive payloads.

### Health checks
Recommended:
- `/health`: process is running.
- `/ready` (optional): required dependencies are available and the service can accept traffic.

Do not make liveness depend on an optional external weather API. A temporary weather outage should not mark the whole application as dead.

### Data freshness
Track:
- Last successful ingestion time
- Last processed event time
- Latest event ingestion time
- Rejected row count
- Last successful model load
- Last model training/evaluation metadata

Alert on stale or failed ingestion using thresholds documented for the project.

### Backups
For hosted PostgreSQL:
- Enable managed backups where available.
- Document retention and restore procedure.
- Test restoring a backup before relying on it.

For local development, use a database dump when a snapshot is needed:

```powershell
docker compose exec -T db pg_dump -U supplychainiq supplychainiq > backup.sql
```

Restore only into the intended database after checking the target:

```powershell
Get-Content .\backup.sql | docker compose exec -T db psql -U supplychainiq -d supplychainiq
```

These examples assume the default Compose service and database/user names. Adjust to the actual configuration.

## 15. Testing before deployment

Run the checks implemented by the project. Example commands:

```powershell
pytest
```

If linting and formatting tools are configured:

```powershell
ruff check .
ruff format --check .
```

Deployment smoke-test checklist:
1. Application starts from a clean clone.
2. Database becomes healthy.
3. Migrations apply to an empty database.
4. Ingestion completes and reports row counts.
5. Health endpoint responds.
6. API list/detail endpoints return expected schemas.
7. Frontend loads and retrieves API data.
8. A shipment event can be ingested idempotently.
9. Alert/risk rules execute as expected.
10. Model prediction works when a valid artifact is present.
11. Application still works when optional weather or ML service is unavailable.
12. Data mode and source provenance are visible.
13. No secrets appear in logs or browser responses.

## 16. Common problems and troubleshooting

| Symptom | Likely cause | Checks / action |
|---|---|---|
| Docker command fails | Docker Desktop engine is stopped | Start Docker Desktop and check `docker info` |
| Port 5432 already in use | Another PostgreSQL service/container is running | Identify the process or change the host port |
| Database connection refused | DB not healthy or wrong host/port | Check `docker compose ps`, logs, and `.env` |
| Authentication failed | Credentials differ between `.env` and Compose volume | Verify values; changing environment variables does not rewrite an existing database user's password |
| API cannot import app module | Wrong working directory or module path | Run from repository root and verify package structure |
| Migration fails | Schema drift or invalid migration | Inspect current revision and migration file; do not delete the database as the first fix |
| Frontend cannot reach API | Wrong API base URL or CORS | Check browser network panel and backend CORS settings |
| Model file not found | Artifact path differs in runtime | Verify `MODEL_PATH` relative to working directory or use a resolved application path |
| Hosted app sleeps | Hosting plan suspends inactive services | Review provider behavior; do not claim continuous real-time monitoring |
| Data appears duplicated | Ingestion is not idempotent | Check stable source IDs, unique constraints, and upsert logic |

## 17. Demo-day runbook

Prepare a repeatable demonstration rather than relying on a sequence of manual fixes.

### Before the demo
- Start Docker Desktop.
- Start PostgreSQL and confirm health.
- Apply migrations.
- Load the prepared, licensed historical sample.
- Start the API and verify `/health`.
- Start the frontend.
- Start the event simulator only if the demonstration requires it.
- Confirm the UI labels historical and simulated data correctly.
- Confirm the model artifact is available or prepare to demonstrate the rule-based fallback.
- Keep a small backup dataset and screenshots available in case of network failure.

### Suggested demonstration flow
1. Open the Overview and explain the data mode.
2. Open the Shipments register and filter delayed or high-risk shipments.
3. Open one shipment and inspect its event timeline.
4. Explain the risk factors and distinguish observed facts from model estimates.
5. Open Alerts and show the trigger evidence and status.
6. Open Suppliers and explain the performance denominator.
7. Open Data Health and show ingestion freshness and data-quality checks.
8. If enabled, start the simulator and show a new simulated event being processed.
9. Explain known limitations and future extensions honestly.

### Stop services
Stop the simulator and application processes with `Ctrl+C`, then stop containers:

```powershell
docker compose down
```

This preserves the named PostgreSQL volume. Use `docker compose down -v` only when intentionally deleting the local database volume.

## 18. Release and versioning

For each demonstrable release:
- Tag the Git commit (for example, `v0.1.0`).
- Record the dataset/source version.
- Record the model version and checksum.
- Include migration revision.
- Update README setup and demo instructions.
- Run tests from a clean environment.
- Keep a short changelog of visible features and known limitations.

Do not label an experimental build as a stable release.

## 19. Deployment acceptance criteria

- [ ] A clean clone can be configured using documented instructions.
- [ ] Dependencies install from the committed dependency file.
- [ ] `.env.example` documents required configuration without real secrets.
- [ ] PostgreSQL starts with a persistent local volume.
- [ ] Migrations create the schema reproducibly.
- [ ] Ingestion is repeatable and reports quality outcomes.
- [ ] API health and readiness behavior are documented.
- [ ] Frontend can connect using configuration rather than hardcoded URLs.
- [ ] Model artifact/version handling is explicit.
- [ ] Optional integrations can fail without taking down core monitoring.
- [ ] Logs are useful and do not expose secrets.
- [ ] Demo runbook works from a fresh start.
- [ ] Hosted deployment, if used, has HTTPS and appropriate network restrictions.
- [ ] Dataset and model redistribution permissions have been checked.

## 20. Decisions to finalize during implementation

Do not hardcode these assumptions before the repository and actual stack are finalized:
- Exact frontend framework and start command
- Exact PostgreSQL version and port mapping
- Exact dependency lock strategy
- Whether API and frontend are containerized in the MVP
- Hosting provider and region
- Managed database provider and backup plan
- Whether the event simulator runs locally or as a hosted worker
- Model artifact storage and release process
- Authentication scope
- Expected ingestion cadence and freshness thresholds

**Deployment rule:** the project is complete only when another person can follow the README, start the system, load the documented sample data, and reproduce the core demonstration without relying on undocumented manual steps.

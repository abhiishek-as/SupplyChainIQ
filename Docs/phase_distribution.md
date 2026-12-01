# SupplyChainIQ — Phase Distribution & Build Roadmap

**Document:** `phase_distribution.md`  
**Product:** SupplyChainIQ — Real-Time Supply Chain Disruption & Risk Intelligence Platform  
**Purpose:** A practical 7-phase plan for building, testing, and delivering the project incrementally.

---

## 1. How to follow this roadmap

Build SupplyChainIQ one working phase at a time. Avoid asking the coding assistant to generate the entire application in one prompt.

For each phase:

1. Read the phase scope and deliverables.
2. Ask Command Code AI to inspect the existing repository before editing.
3. Implement only the current phase.
4. Run the application and the phase-specific tests.
5. Review the code and understand the important decisions.
6. Fix issues before moving forward.
7. Commit the working result to Git.
8. Update the README and progress tracker.

### Definition of done

A phase is complete only when:
- Its deliverables exist.
- The application still runs.
- Its acceptance checks pass.
- Data and metrics are based on verified fields, not assumptions.
- Setup and usage instructions are updated.
- The work is committed to Git.

The phases are sequential because later work depends on earlier work. In particular, dataset inspection must happen before finalizing the database, ML features, or dashboard metrics.

## 2. The 7-phase project plan

<escape>
PHASE 1 — Project setup and dataset audit
        ↓
PHASE 2 — Database and backend foundation
        ↓
PHASE 3 — Data ingestion, shipment APIs and event processing
        ↓
PHASE 4 — Monitoring, risk scoring and alerts
        ↓
PHASE 5 — Machine learning delay prediction
        ↓
PHASE 6 — Frontend control tower and reporting
        ↓
PHASE 7 — Testing, deployment and final demonstration
</escape>

| Phase | Main outcome |
|---|---|
| 1 | Verified dataset, repository and development environment |
| 2 | PostgreSQL schema, migrations and FastAPI foundation |
| 3 | Repeatable data pipeline, shipment APIs and event history |
| 4 | Operational monitoring, explainable risk scores and alerts |
| 5 | Evaluated delay prediction model and prediction API |
| 6 | Complete user interface and reporting |
| 7 | Tested, documented, deployable project and final demo |

---

# PHASE 1 — Project setup and dataset audit

<badge color="success">Start here</badge>

**Goal:** Set up the project workspace and verify what the selected dataset actually contains.

### Tasks

1. Create the GitHub repository.
2. Create the initial project folder structure.
3. Add `.gitignore`, `.env.example`, `README.md` and `requirements.txt`.
4. Create and activate a Python 3.12 virtual environment.
5. Select a candidate supply-chain dataset.
6. Inspect the dataset license and permitted usage.
7. Inspect file formats, row counts, columns, data types, missing values, duplicates and date ranges.
8. Identify actual shipment, supplier, product, order, delivery and location fields.
9. Determine which planned features are supported by the data.
10. Create a data dictionary and dataset audit report.

### Dataset audit checklist

- [ ] Source and download location recorded.
- [ ] License and redistribution terms checked.
- [ ] Dataset version or download date recorded.
- [ ] Row count and column list recorded.
- [ ] Unique identifiers inspected.
- [ ] Missing values and duplicates measured.
- [ ] Date fields parsed and ranges checked.
- [ ] Status values enumerated.
- [ ] Potential ML target identified.
- [ ] Leakage-prone columns identified.
- [ ] Unsupported features removed from MVP scope.

### Deliverables

- GitHub repository with initial structure.
- `docs/data_audit.md`
- `docs/data_dictionary.md`
- A small permitted sample fixture, if licensing allows.
- Confirmed MVP feature list based on the actual data.

### Acceptance checks

- Python environment can be created and dependencies installed.
- An audit script runs against the selected dataset.
- Every proposed database field maps to a real source field or a documented derived field.
- You can explain which information is historical, simulated, external or predicted.

### Do not do yet

- Do not create the complete database schema using guessed columns.
- Do not train the ML model.
- Do not create dashboard metrics the dataset cannot support.
- Do not claim access to live carrier or GPS feeds.

**Git checkpoint:** `phase-1-data-audit`

---

# PHASE 2 — Database and backend foundation

**Goal:** Build the application's technical foundation and establish a reliable database connection.

### Tasks

1. Finalize the physical data model using Phase 1 findings.
2. Start PostgreSQL locally using Docker Compose.
3. Configure SQLAlchemy 2.x and Psycopg.
4. Configure Alembic database migrations.
5. Implement application settings using environment variables.
6. Create the FastAPI application entry point.
7. Add `/health` and, if useful, `/ready` endpoints.
8. Implement database session management.
9. Add structured logging and consistent error responses.
10. Set up Pytest and basic unit/integration testing.

### Database design principles

Use only entities justified by the dataset and implemented features. Candidate entities include:
- Suppliers
- Products
- Shipments or orders
- Shipment events
- Ingestion runs
- Data-quality results
- Risk assessments
- Alerts

Add inventory, warehouse, route or weather tables only if the data and feature require them.

Important rules:
- Use stable primary and foreign keys.
- Add unique constraints for source identifiers and event deduplication.
- Use a consistent timezone strategy; prefer UTC internally.
- Store event occurrence time separately from ingestion time.
- Use migrations for schema changes.
- Do not create tables merely because they appear in an architecture diagram.

### Deliverables

- Working PostgreSQL service.
- SQLAlchemy models.
- Initial Alembic migration.
- FastAPI application skeleton.
- Configuration and database connection modules.
- Health/readiness endpoints.
- Basic test configuration.

### Acceptance checks

- `docker compose up -d db` starts PostgreSQL.
- `alembic upgrade head` creates the schema on an empty database.
- FastAPI starts without import/configuration errors.
- `/health` responds successfully.
- Database connectivity is verified.
- Tests pass locally.

**Git checkpoint:** `phase-2-backend-foundation`

---

# PHASE 3 — Data ingestion, shipment APIs and event processing

**Goal:** Load trusted supply-chain data and expose shipment information and event history through the backend.

This phase combines the data pipeline and the shipment API because both depend on the finalized database model.

### Part A — Data ingestion and validation

1. Implement source file configuration and path handling.
2. Read the selected CSV/Excel/Parquet dataset.
3. Validate required columns and data types.
4. Normalize field names and documented status values.
5. Parse dates and timestamps consistently.
6. Handle missing values using documented rules.
7. Detect duplicate records.
8. Validate key relationships and impossible date sequences.
9. Load valid records into the appropriate database tables.
10. Record ingestion run metadata and rejected-row summaries.
11. Make the pipeline safe to rerun.
12. Add a documented command-line entry point.

### Part B — Shipment and event APIs

1. Define Pydantic request and response schemas.
2. Implement repository/data-access functions.
3. Implement shipment list endpoint.
4. Add search, filtering, sorting and pagination.
5. Implement shipment detail endpoint.
6. Implement shipment event-history endpoint.
7. Implement event ingestion endpoint if required.
8. Add stable event identifiers and idempotency handling.
9. Distinguish event time from ingestion time.
10. Add an optional event simulator for demonstrations.

### Suggested API surface

Adapt route names to the final database schema:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Application health |
| GET | `/api/v1/shipments` | Search and list shipments |
| GET | `/api/v1/shipments/{shipment_id}` | Shipment details |
| GET | `/api/v1/shipments/{shipment_id}/events` | Shipment event history |
| POST | `/api/v1/events` | Ingest an operational or simulated event |
| GET | `/api/v1/suppliers` | List suppliers, if supported |
| GET | `/api/v1/suppliers/{supplier_id}` | Supplier details, if supported |

### Event simulator rules

- Simulator output must be labeled as simulated.
- It must not overwrite historical source records.
- It should have a configurable event rate and deterministic seed.
- It should support start and stop.
- Replayed events must not create duplicates.
- Never describe simulator events as live carrier or GPS data.

### Deliverables

- Repeatable ingestion pipeline.
- Data validation and quality summary.
- Ingestion run tracking.
- Shipment list/detail/event API routes.
- API schemas and pagination/filtering.
- Optional event simulator.
- Tests for ingestion, endpoints and idempotency.

### Acceptance checks

- A clean database can be populated from the source.
- Re-running ingestion does not duplicate records.
- Accepted, rejected, source and loaded row counts are reconcilable.
- Invalid rows are reported rather than silently discarded.
- Shipment list, filters and detail return correct records.
- Event history is ordered and traceable.
- Reposting the same event does not create a duplicate.
- The API works when the simulator is stopped.

**Git checkpoint:** `phase-3-ingestion-and-apis`

---

# PHASE 4 — Monitoring, risk scoring and alerts

**Goal:** Detect operational exceptions and explain why a shipment or supplier needs attention.

### Tasks

1. Define monitoring rules using fields confirmed by the data audit.
2. Implement overdue shipment detection.
3. Implement inactivity detection only if event timestamps are reliable.
4. Implement repeated exception detection where history supports it.
5. Define risk score inputs and weights in one backend module/configuration.
6. Define severity levels and thresholds.
7. Generate alerts with rule identifiers and supporting evidence.
8. Prevent duplicate active alerts for the same condition.
9. Implement alert list and detail endpoints.
10. Implement acknowledge, resolve and dismiss actions if in scope.
11. Record assessment timestamps and rule versions.
12. Add tests for thresholds, edge cases and duplicate prevention.

### Possible monitoring rules

Implement only rules whose input fields exist and have trustworthy meanings:
- Expected delivery time has passed and shipment is not delivered.
- No new event has been received within a documented threshold.
- Shipment has a known exception status.
- Supplier has a repeated late-delivery pattern with a sufficient sample size.

### Risk score design

Start with a transparent rule-based score:
- Define every contributing factor.
- Define each factor's range and weight.
- Document how missing features are handled.
- Store assessment time and rule version.
- Show the top contributing factors to users.

A heuristic score is not a calibrated probability. Label it **risk score**, not “87% chance of delay.”

### Deliverables

- Monitoring service.
- Risk scoring service.
- Alert persistence and lifecycle.
- Risk and alert API endpoints.
- Documented rule definitions and severity thresholds.
- Automated tests.

### Acceptance checks

- Known overdue test cases trigger the expected alert.
- Non-overdue test cases do not trigger that rule.
- Every alert displays its rule and supporting evidence.
- Re-running monitoring does not create uncontrolled duplicates.
- Rule-based monitoring still works when ML is unavailable.
- Risk scores are deterministic and documented.

**Git checkpoint:** `phase-4-monitoring-and-alerts`

---

# PHASE 5 — Machine learning delay prediction

**Goal:** Train and evaluate a model that estimates delivery delay using only information available at the time a prediction would be made.

**Prerequisite:** Phase 1 must confirm that the dataset has a defensible target and sufficient prediction-time features. If not, revise or remove the ML feature rather than forcing a misleading model.

### Tasks

1. Define the prediction question precisely.
2. Define the target label and prediction point.
3. Exclude post-outcome and leakage-prone fields.
4. Build a reproducible feature engineering pipeline.
5. Establish a simple baseline model.
6. Use a time-aware train/validation/test strategy where appropriate.
7. Train and compare suitable candidate models.
8. Evaluate class imbalance and threshold trade-offs.
9. Check probability calibration if displaying probabilities.
10. Save the model artifact and metadata.
11. Build a prediction service and API endpoint.
12. Add supported feature explanations.
13. Document limitations and retraining requirements.

### Critical leakage checks

Do not use information that would only become available after delivery or after the prediction point. Depending on the dataset, leakage candidates may include:
- Actual delivery timestamp
- Final delivery status
- Actual delay duration
- Post-delivery review fields
- Any target-derived field
- Features calculated using future events

A random train/test split may be inappropriate if it allows future records to inform predictions about earlier records. Choose and document a validation strategy that reflects the intended use.

### Evaluation

Choose metrics according to the target:
- Classification: precision, recall, F1, ROC-AUC and PR-AUC as appropriate.
- Regression: MAE, RMSE and error distribution.
- Probability output: calibration assessment and reliability analysis.

Do not report accuracy alone, particularly when delay labels are imbalanced.

### Deliverables

- Target and feature definition.
- Training and evaluation scripts.
- Baseline and candidate model results.
- Saved model artifact and metadata.
- Prediction service/API.
- Model limitations document.

### Acceptance checks

- Training can be reproduced from documented inputs.
- Leakage-prone columns are excluded and documented.
- Evaluation uses a suitable holdout strategy.
- Metrics are calculated on held-out data.
- Prediction endpoint validates input and returns model version.
- Rule-based monitoring works if the model is unavailable.
- UI can distinguish predicted delay from observed delay.

**Git checkpoint:** `phase-5-delay-prediction`

---

# PHASE 6 — Frontend control tower and reporting

**Goal:** Build the complete user-facing application using real API responses and validated metric definitions.

### Prerequisites

- Shipment and event APIs work.
- Monitoring and alert APIs work.
- Supplier data/API exists if supplier pages are included.
- ML prediction API exists, or the UI has a clear unavailable state.

### Part A — Frontend

1. Create the application shell and navigation.
2. Add data-mode and data-freshness indicators.
3. Build the Overview dashboard.
4. Build the Shipments register with search and filters.
5. Build Shipment detail with event timeline.
6. Build Alerts register and detail.
7. Build Supplier performance pages if data supports them.
8. Build Risk & Predictions page.
9. Build Data Health and Methodology pages.
10. Add loading, empty, error, stale and partial-data states.
11. Make layouts responsive and keyboard accessible.
12. Reconcile displayed metrics against backend/SQL calculations.

Recommended UI implementation order:
1. Navigation and application shell.
2. Shipments list.
3. Shipment detail.
4. Alerts.
5. Overview.
6. Suppliers.
7. Risk & Predictions.
8. Data Health and Methodology.

### Part B — Reporting

1. Create SQL reporting views for agreed KPIs.
2. Connect Power BI to PostgreSQL or approved reporting views.
3. Build an executive overview.
4. Build delivery performance trends.
5. Build supplier performance reports.
6. Build delay, exception and alert analysis.
7. Reconcile Power BI totals against the application and SQL.

Only build reports that are supported by the actual dataset.

### UX rules

- Historical, simulated, external and predicted data must be distinguishable.
- Do not show a generic “LIVE” label for simulated events.
- Do not show missing values as zero.
- Supplier performance rates must show sample counts.
- Rule-based risk scores must not be presented as ML probabilities.
- Every KPI must have a documented definition.
- Backend owns calculations; frontend should not independently reimplement KPI formulas.

### Deliverables

- Working frontend and reusable components.
- API client and response types.
- Core operational pages.
- SQL reporting views.
- Power BI report file, if Power BI is part of the selected stack.
- UI and reporting validation checklist.

### Acceptance checks

- Pages use real API data or clearly labeled empty/demo states.
- Search and filters return expected records.
- Shipment detail shows traceable event history.
- Alert actions persist through the API if implemented.
- Data provenance and freshness are visible.
- Dashboard and Power BI figures reconcile with backend/SQL.
- Core workflows work on desktop and tablet.
- Loading, empty, error, stale and partial-data states are handled.

**Git checkpoint:** `phase-6-frontend-and-reporting`

---

# PHASE 7 — Testing, deployment and final demonstration

**Goal:** Make SupplyChainIQ reliable, reproducible, documented and ready to demonstrate.

### Part A — Testing and hardening

1. Add unit tests for transformations, monitoring rules and feature engineering.
2. Add API integration tests.
3. Add end-to-end tests for key user journeys.
4. Add ingestion quality and reconciliation tests.
5. Test database, weather API and model-artifact failure behavior.
6. Review security, environment configuration and logging.
7. Profile slow queries and add justified indexes.
8. Review UI accessibility and responsive behavior.
9. Run the full setup from a clean clone.

### Part B — Deployment

1. Finalize Docker Compose and runtime configuration.
2. Confirm database persistence and migration procedure.
3. Configure API startup without development auto-reload.
4. Configure frontend/API URLs for the target environment.
5. Deploy a hosted demo only after local deployment is stable.
6. Configure HTTPS, CORS and secrets if publicly hosted.
7. Document backup and restore procedures where applicable.
8. Confirm that optional services can fail without disabling core monitoring.

### Part C — Documentation and demo

The final README should include:
- Problem statement and goals.
- Features and known limitations.
- Architecture diagram.
- Tech stack and rationale.
- Dataset source, license and provenance.
- Local setup instructions.
- Environment variable reference.
- Database migration and ingestion commands.
- API documentation URL.
- Frontend startup instructions.
- ML evaluation summary.
- Screenshots or demo link.
- Test instructions.

### Suggested final demo sequence

1. Start PostgreSQL.
2. Apply migrations.
3. Load the historical dataset.
4. Start the API.
5. Start the frontend.
6. Show the overview and explain data provenance.
7. Filter delayed or high-risk shipments.
8. Open one shipment and inspect its event timeline.
9. Show an alert and the evidence behind it.
10. Show supplier performance with sample size.
11. Show an ML prediction and evaluation summary, if implemented.
12. Start the simulator and show a clearly labeled simulated event.
13. Open Data Health and explain limitations.

### Deliverables

- Automated test suite and test results.
- Deployment configuration.
- Updated README and setup instructions.
- Demo runbook.
- Known limitations and future-work list.
- Tagged Git release.

### Acceptance checks

- Another person can follow the README from a clean clone.
- The full demo works without undocumented manual steps.
- Migrations and ingestion can be reproduced.
- Tests pass in a clean environment.
- No credentials or secrets are committed or exposed in logs.
- Dataset and model provenance are recorded.
- The team can explain the architecture, rules, ML evaluation and limitations.

**Git checkpoint:** `v1.0.0-demo`

---

## 3. Optional advanced extensions — after the 7 phases

These are not required for the MVP. Add them only when the core project works and there is a clear engineering reason.

### Advanced A — Streaming event ingestion
- Add Kafka or Redpanda.
- Publish shipment events to a topic.
- Consume and validate events.
- Handle retries, duplicates and late-arriving events.
- Add consumer lag and dead-letter handling.

### Advanced B — Workflow orchestration
- Add Airflow or another orchestrator.
- Schedule ingestion and data-quality checks.
- Track retries and pipeline run history.

### Advanced C — Time-series and geospatial analysis
- Consider TimescaleDB only if query patterns justify it.
- Add route maps only when coordinates and route semantics are reliable.
- Add weather correlation only when location/time matching is defensible.

### Advanced D — Production readiness
- Add authentication and role-based authorization.
- Add rate limiting and audit logs.
- Add managed secrets, backups, monitoring and alerting.
- Add CI/CD and deployment rollback procedures.
- Conduct a security review.

Do not add infrastructure just to list technologies on a resume. Each extension should solve a demonstrated problem.

## 4. Suggested work schedule

This is a rough planning guide, not a fixed deadline. Dataset complexity and debugging may change the duration.

| Work block | Phases | Focus |
|---|---|---|
| 1 | 1–2 | Dataset audit, repository, database and API foundation |
| 2 | 3 | Ingestion, validation, shipment APIs and event processing |
| 3 | 4 | Monitoring, risk scores and alerts |
| 4 | 5 | ML target, leakage checks, training and evaluation |
| 5 | 6 | Frontend and Power BI reporting |
| 6 | 7 | Testing, deployment, documentation and demo |

A phase may take longer than one work block. Do not skip acceptance checks to meet a calendar estimate.

## 5. Git workflow

Use a branch for each phase or feature. Example:

```powershell
git checkout -b phase/1-data-audit
# implement and test Phase 1
git add .
git commit -m "Complete phase 1 data audit"
git checkout main
git merge phase/1-data-audit
```

For solo work, direct commits to `main` are also possible, but create a commit after every verified milestone.

Suggested checkpoints:
- `phase-1-data-audit`
- `phase-2-backend-foundation`
- `phase-3-ingestion-and-apis`
- `phase-4-monitoring-and-alerts`
- `phase-5-delay-prediction`
- `phase-6-frontend-and-reporting`
- `v1.0.0-demo`

Never commit `.env`, credentials, restricted raw datasets or unreviewed model artifacts.

## 6. Instructions for Command Code AI

At the start of each phase, provide these project documents:
- `PRD_SupplyChainIQ.md`
- `architecture.md`
- `techstack.md`
- `uiux.md`
- `deployment.md`
- `phase_distribution.md`
- The actual dataset audit and data dictionary after Phase 1.

### Reusable phase prompt

> We are building SupplyChainIQ. Read the supplied project documents and implement **Phase [N] only** from `phase_distribution.md`.
>
> Before changing files:
> 1. Inspect the repository and report its current structure.
> 2. Identify which requirements for this phase already exist.
> 3. List the files you plan to create or modify.
> 4. Identify assumptions and ask only if a decision blocks implementation.
>
> Implementation rules:
> - Do not implement future phases.
> - Do not invent dataset columns, records, APIs or metrics.
> - Follow the actual data dictionary and existing architecture.
> - Keep business logic out of UI components.
> - Add tests for the phase's core behavior.
> - Update setup documentation when commands or configuration change.
> - Do not overwrite working code without explaining why.
>
> After implementation:
> 1. Summarize files changed and design decisions.
> 2. Give exact PowerShell commands to run.
> 3. Run or describe the relevant tests and their results.
> 4. List known limitations and outstanding acceptance checks.
> 5. Stop and wait for approval before starting the next phase.

## 7. Master progress tracker

Update this checklist as the project progresses.

- [ ] Phase 1 — Project setup and dataset audit
- [ ] Phase 2 — Database and backend foundation
- [ ] Phase 3 — Data ingestion, shipment APIs and event processing
- [ ] Phase 4 — Monitoring, risk scoring and alerts
- [ ] Phase 5 — Machine learning delay prediction
- [ ] Phase 6 — Frontend control tower and reporting
- [ ] Phase 7 — Testing, deployment and final demonstration
- [ ] Optional advanced extensions — only if justified

## 8. What to do first

Start with **Phase 1 only**.

Your first task is to select and inspect the actual dataset. Once the audit is complete, we can finalize the database schema and move to Phase 2.

**Project rule:** each phase must leave behind something that runs, can be tested and can be explained. Build one dependable end-to-end system incrementally rather than many disconnected features.

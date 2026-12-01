# SupplyChainIQ --- System Architecture

**Version:** 1.0\
**Status:** Initial architecture specification\
**Related document:** `PRD_SupplyChainIQ.md`\
**Architecture style:** Modular monolith with event-driven processing\
**Initial deployment:** Local development and demonstration

## 1. Purpose

This document describes the technical architecture of SupplyChainIQ, a
supply-chain monitoring and risk intelligence platform. It defines
system components, data flows, database responsibilities, APIs, event
processing, analytics, machine learning, reporting, deployment and
implementation sequence.

The MVP prioritizes a complete, traceable workflow using Python, FastAPI
and PostgreSQL. Kafka, microservices and cloud deployment are optional
extensions, not prerequisites.

## 2. Architecture principles

1.  Build a working end-to-end workflow before adding infrastructure
    complexity.
2.  Treat PostgreSQL as the operational system of record.
3.  Preserve shipment event history; derive current shipment state from
    accepted events.
4.  Make ingestion and event processing idempotent.
5.  Clearly distinguish historical, simulated, API-derived, observed and
    predicted data.
6.  Make every alert and risk assessment traceable to evidence and a
    rule or model version.
7.  Keep business logic out of API route handlers.
8.  Do not invent unavailable dataset fields or claim simulated events
    are real tracking.
9.  Keep ML optional to core monitoring: rule-based alerts must continue
    if a model is unavailable.
10. Add infrastructure only when a demonstrated requirement justifies
    it.

## 3. System context and boundaries

### Users

-   **Supply-chain analyst:** reviews shipment performance, delays and
    risk patterns.
-   **Logistics coordinator:** investigates alerts and records
    resolution.
-   **Supplier manager:** reviews supplier delivery performance.
-   **Warehouse manager:** reviews inventory exposure where suitable
    inventory data exists.

### External inputs

-   Historical supply-chain CSV dataset.
-   Weather observations or forecasts from a documented external API.
-   Python shipment-event simulator for reproducible demonstrations.

### System responsibilities

-   Ingest, validate and persist data.
-   Maintain shipment and supplier records.
-   Accept and process shipment events.
-   Derive current shipment status.
-   Detect overdue, inactive and explicitly delayed shipments.
-   Calculate supplier performance and explainable risk indicators.
-   Train and evaluate a delay-prediction model where data supports it.
-   Expose operational APIs and Power BI reporting views.

### Out of scope

The MVP does not control physical logistics operations, guarantee GPS
tracking, reroute real shipments, place orders, guarantee delivery
outcomes or autonomously make procurement decisions.

## 4. High-level architecture

``` mermaid
flowchart TD
    A[Historical CSV] --> B[Python ETL Pipeline]
    C[Weather API] --> D[Weather Ingestion Job]
    E[Python Event Simulator] --> F[FastAPI Event Endpoint]
    B --> G[Validation and Transformation]
    D --> G
    G --> H[(PostgreSQL)]
    F --> I[Event Validation and Processing]
    I --> H
    H --> J[Shipment Monitoring]
    H --> K[Supplier Analytics]
    H --> L[ML Prediction Pipeline]
    J --> M[Alerts and Risk Assessments]
    K --> M
    L --> M
    M --> H
    H --> N[FastAPI Read APIs]
    H --> O[Power BI Reports]
    N --> P[Optional Streamlit UI]
```

  -----------------------------------------------------------------------
  Layer                   Responsibility          Technology
  ----------------------- ----------------------- -----------------------
  Source                  Historical data,        CSV, external API,
                          weather and simulated   Python
                          events                  

  Ingestion               Read, validate,         Python, Pandas
                          normalize and load      

  Application             Business logic, event   FastAPI
                          processing and APIs     

  Persistence             Operational and         PostgreSQL
                          historical records      

  Intelligence            Rules, metrics,         Python, SQL,
                          predictions and risk    Scikit-learn

  Presentation            Operational UI and BI   Optional Streamlit,
                          reporting               Power BI

  Runtime                 Local services and      Docker Compose,
                          configuration           environment variables
  -----------------------------------------------------------------------

## 5. Component architecture

### 5.1 Historical data ingestion

Responsibilities: - Inspect source files and expected columns. -
Validate schema and data types. - Normalize identifiers, categories,
timestamps and numeric values. - Detect duplicate business records. -
Separate accepted and rejected records. - Record ingestion metadata and
validation outcomes. - Load data into PostgreSQL using repeatable,
idempotent logic.

Pipeline:

``` text
CSV source
  -> Schema inspection
  -> Raw staging
  -> Validation and normalization
  -> Accepted records -> PostgreSQL
  -> Rejected records -> quarantine/error report
  -> Ingestion summary
```

Keep source data or an auditable raw representation. Do not silently
discard invalid records. Final field mappings must be based on
inspection of the actual selected dataset.

### 5.2 Weather ingestion

A scheduled Python job calls the configured provider, validates the
response, normalizes units and timestamps, and stores provider,
location, observation/forecast time, retrieval time and values. Failed
calls and stale data must be visible.

Weather is contextual evidence only. It does not prove that a shipment
was delayed.

### 5.3 Shipment event simulator

The simulator creates plausible, clearly labeled events for sample
shipments. Supported initial event types:

-   `CREATED`
-   `PICKED_UP`
-   `IN_TRANSIT`
-   `DELAY_REPORTED`
-   `WEATHER_RISK`
-   `ARRIVED_AT_WAREHOUSE`
-   `DELIVERED`

Each event has a unique event ID, shipment ID, event type, event
timestamp, generation/ingestion timestamp, source type and optional
location. The simulator must respect lifecycle rules and support
deterministic scenarios for testing.

It must not claim to generate genuine GPS or carrier telemetry.

### 5.4 FastAPI application

Responsibilities: - Validate requests using Pydantic schemas. - Expose
versioned REST endpoints. - Call application services. - Manage
transactions through the persistence layer. - Return consistent
responses and errors. - Publish OpenAPI documentation.

Keep route handlers thin. Put business logic in services.

### 5.5 Event processing service

For each event: 1. Validate its schema and event type. 2. Check its
unique idempotency key. 3. Verify the shipment exists. 4. Persist the
event. 5. Recompute or update derived shipment state. 6. Evaluate
relevant monitoring rules. 7. Persist or update alerts.

Store event time separately from ingestion time. Handle late-arriving
events without corrupting the timeline or regressing a delivered
shipment to an earlier state. The event history is the source of truth;
current status is a derived convenience.

### 5.6 Shipment monitoring service

Initial rules: - Expected delivery time has passed and shipment is not
delivered. - No accepted event has arrived within a configurable
inactivity threshold. - An explicit delay event has been received.

Each rule has a stable ID, description, configurable threshold,
severity, evaluation time, evidence and deduplication key. Repeated
evaluation must not create unlimited duplicate active alerts.

### 5.7 Supplier analytics service

Calculate: - Total eligible shipments. - Delivered shipments. - On-time
delivery rate. - Late shipment rate. - Average positive delivery
delay. - Cancellation rate only if supported by source data. - Recent
performance trend.

Define eligibility and time windows. Display sample counts. Mark
suppliers with insufficient observations as low-evidence rather than
implying certainty.

### 5.8 Machine-learning service

Initial delay-prediction workflow: 1. Build a training dataset from
verified historical records. 2. Define the delay label from scheduled
and actual delivery timestamps. 3. Define the intended prediction time.
4. Exclude fields unavailable at prediction time and other
target-leaking fields. 5. Create a time-aware split where feasible. 6.
Train a simple baseline, then compare a tree-based model if appropriate.
7. Evaluate precision, recall, F1, ROC-AUC and class balance. 8. Persist
preprocessing and model artifacts. 9. Store prediction time, model
version, shipment ID and output.

The chosen model must be based on measured evaluation results, not
assumed in advance. Public dataset performance may not generalize to a
real company; document this limitation.

### 5.9 Risk assessment service

Keep these concepts separate: - **Observed status:** derived from
accepted shipment events. - **Rule-based alert:** a configured condition
was met. - **Predicted delay probability:** output from an evaluated
model. - **Composite risk category:** a documented combination of
signals, if implemented.

For each assessment store entity, timestamp, score/category, method and
version, contributing factors, source references and model version where
relevant. Do not label an uncalibrated heuristic score as a probability.

### 5.10 Alert management service

Alert lifecycle:

``` text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

Persist alert type, severity, related entity, triggering rule, evidence,
detection time, status, acknowledgement time and resolution note. Use a
stable deduplication key to avoid repeated active alerts for the same
condition.

### 5.11 Reporting and user interface

**Power BI** connects to curated PostgreSQL reporting views and presents
operational KPIs, shipment performance, supplier metrics, alerts and
risk trends.

**Optional Streamlit UI** supports shipment investigation, alert review
and simple operational actions through FastAPI. It is not a replacement
for Power BI reporting.

## 6. Database architecture

PostgreSQL is the MVP system of record. The following is a conceptual
model; exact columns and relationships must be finalized after dataset
inspection.

``` mermaid
erDiagram
    SUPPLIERS ||--o{ SHIPMENTS : supplies
    PRODUCTS ||--o{ SHIPMENTS : contains
    WAREHOUSES ||--o{ SHIPMENTS : receives
    SHIPMENTS ||--o{ SHIPMENT_EVENTS : has
    SHIPMENTS ||--o{ RISK_ASSESSMENTS : assessed
    SHIPMENTS ||--o{ ALERTS : triggers
    WAREHOUSES ||--o{ INVENTORY_SNAPSHOTS : stores
    PRODUCTS ||--o{ INVENTORY_SNAPSHOTS : measured
    INGESTION_RUNS ||--o{ DATA_QUALITY_RESULTS : produces
```

### 6.1 Core tables

  -----------------------------------------------------------------------
  Table                               Purpose / key fields
  ----------------------------------- -----------------------------------
  `suppliers`                         Supplier ID, name, source key,
                                      location, timestamps

  `products`                          Product ID, name, category, source
                                      key

  `warehouses`                        Warehouse ID, name, location and
                                      optional coordinates

  `shipments`                         Shipment ID, source key,
                                      supplier/product/warehouse
                                      references, origin, destination,
                                      mode, expected/actual delivery,
                                      derived status, data origin

  `shipment_events`                   Event ID, unique external event
                                      key, shipment ID, type, event time,
                                      ingestion time, source type,
                                      optional location and JSONB payload

  `inventory_snapshots`               Snapshot ID, warehouse/product
                                      references, quantity and snapshot
                                      time

  `weather_observations`              Provider, location,
                                      observation/forecast time,
                                      retrieval time, weather values and
                                      optional raw JSONB

  `risk_assessments`                  Entity type/ID, timestamp,
                                      score/category, method/version,
                                      factors JSONB and optional model
                                      version

  `alerts`                            Type, severity, entity, rule,
                                      deduplication key, status,
                                      timestamps, resolution note and
                                      evidence JSONB

  `ingestion_runs`                    Source, start/end time, status, row
                                      counts and error summary

  `data_quality_results`              Ingestion run, check, severity,
                                      affected count and details
  -----------------------------------------------------------------------

### 6.2 Constraints and indexes

Use: - Primary keys and foreign keys. - Unique constraints for stable
source keys and event idempotency keys. - Check constraints for valid
status and severity values. - Indexes on shipment status, expected
delivery time, supplier ID, event shipment ID and event time. -
Composite indexes based on measured query patterns.

Do not add indexes indiscriminately. Inspect query plans and measure
before optimizing.

### 6.3 Event history and current state

`shipment_events` is the durable event history.
`shipments.current_status` is a derived field for efficient list
queries.

Rules: - Preserve event and ingestion timestamps separately. - Handle
late-arriving events. - Do not regress terminal states because an older
event arrived late. - Define handling for invalid or contradictory
transitions. - Keep corrections auditable.

### 6.4 Reporting views

Proposed views: - `vw_shipment_overview` -
`vw_shipment_delivery_performance` - `vw_supplier_performance` -
`vw_active_alerts` - `vw_risk_assessment_latest` -
`vw_inventory_exposure` (only if inventory data is sufficient)

Power BI should use curated views where practical so metric definitions
remain consistent.

## 7. Key data flows

### 7.1 Historical ingestion

``` mermaid
sequenceDiagram
    participant User
    participant ETL as Python Pipeline
    participant DB as PostgreSQL
    User->>ETL: Start ingestion
    ETL->>ETL: Inspect, parse and validate
    ETL->>DB: Create ingestion run
    ETL->>DB: Load accepted records
    ETL->>DB: Store rejected-row and quality results
    ETL->>DB: Complete ingestion summary
    ETL-->>User: Report accepted and rejected counts
```

### 7.2 Event ingestion

``` mermaid
sequenceDiagram
    participant Sim as Event Simulator
    participant API as FastAPI
    participant Svc as Event Service
    participant DB as PostgreSQL
    participant Mon as Monitoring Service
    Sim->>API: POST event
    API->>Svc: Validate event
    Svc->>DB: Check unique event key
    alt New event
        Svc->>DB: Insert event and update derived state
        Svc->>Mon: Evaluate relevant rules
        Mon->>DB: Insert/update alert
        Svc-->>API: Accepted
    else Duplicate event
        Svc-->>API: Duplicate-safe response
    end
    API-->>Sim: Response
```

### 7.3 Delay prediction

A training job builds leakage-aware features and evaluates a model. The
saved preprocessing/model pipeline is used for inference. Predictions
are stored with model version and timestamp. Predictions must be
visually distinguished from observed shipment status.

### 7.4 Alert lifecycle

A monitoring rule detects a condition, gathers supporting evidence and
creates or updates a deduplicated alert. A coordinator acknowledges it,
investigates and resolves it with a note. The history remains queryable.

### 7.5 Weather context

A scheduled job retrieves weather data, validates and stores it with
timestamps. A matching process associates it with a shipment only when
location and time are sufficiently supported. The risk service records
the contextual factor and its source.

## 8. API architecture

### Conventions

-   Base prefix: `/api/v1`
-   JSON request and response bodies.
-   Pydantic validation.
-   Pagination for list endpoints.
-   Consistent error structure.
-   UTC timestamps in storage and API contracts.
-   OpenAPI documentation via FastAPI.

### Proposed endpoints

  -----------------------------------------------------------------------------------------------
  Method                  Endpoint                                        Purpose
  ----------------------- ----------------------------------------------- -----------------------
  GET                     `/health`                                       Health check

  GET                     `/api/v1/shipments`                             List/filter shipments

  GET                     `/api/v1/shipments/{shipment_id}`               Shipment details

  GET                     `/api/v1/shipments/{shipment_id}/events`        Event timeline

  POST                    `/api/v1/events`                                Ingest event

  GET                     `/api/v1/suppliers`                             List suppliers

  GET                     `/api/v1/suppliers/{supplier_id}/performance`   Supplier metrics

  GET                     `/api/v1/alerts`                                List/filter alerts

  GET                     `/api/v1/alerts/{alert_id}`                     Alert detail and
                                                                          evidence

  PATCH                   `/api/v1/alerts/{alert_id}`                     Acknowledge/resolve

  GET                     `/api/v1/risks/latest`                          Latest assessments

  POST                    `/api/v1/predictions/delay`                     Request delay
                                                                          prediction

  GET                     `/api/v1/inventory`                             Inventory summary, if
                                                                          implemented
  -----------------------------------------------------------------------------------------------

### Example event payload

``` json
{
  "event_id": "evt-demo-1001",
  "shipment_id": "SH1001",
  "event_type": "IN_TRANSIT",
  "event_time": "2026-12-01T08:30:00Z",
  "source_type": "simulator",
  "location_name": "Sample Transit Hub"
}
```

The API validates the shipment, event type, timestamp and unique event
ID before persistence. This is an illustrative contract, not an actual
response.

## 9. ML and risk design

### Delay prediction

-   Define target from scheduled and actual delivery timestamps.
-   Define prediction time explicitly.
-   Exclude post-outcome fields and features derived from the target.
-   Prefer time-based evaluation where possible.
-   Compare a simple baseline with a candidate tree-based model.
-   Report precision, recall, F1, ROC-AUC, confusion matrix and class
    balance.
-   Persist model version and evaluation metadata.

### Supplier risk

Start with transparent metrics, not an opaque model. Include sample
counts and observation windows. Any weighting must be documented.

### Shipment risk

Keep observed facts, rule alerts, ML predictions and composite scores
separate. A heuristic score is not a calibrated probability.

## 10. Power BI design

Connection path:

``` text
PostgreSQL -> Curated SQL views -> Power BI Desktop -> Reports
```

Use a read-only reporting database role where practical.

### Report pages

**Executive overview** - Total shipments. - Delivered, in-transit and
delayed counts. - On-time delivery rate. - Open high-severity alerts. -
Shipment volume trend.

**Shipment operations** - Status distribution. - Overdue and inactive
shipments. - Delay by mode/route where supported. - Shipment detail
filters.

**Supplier performance** - Shipment volume. - On-time delivery rate. -
Average delay. - Late rate and sample count. - Supplier trends.

**Risk and disruptions** - Alerts by severity and type. - Risk category
distribution. - Predicted delay distribution. - Disruption trends.

Dashboard measures must reconcile with independent SQL queries. Define
eligibility rules for missing or invalid timestamps.

## 11. Deployment and runtime

### MVP local services

-   PostgreSQL.
-   FastAPI application.
-   Python event simulator.
-   Historical ingestion scripts.
-   Weather job, if enabled.
-   Monitoring and ML scripts.
-   Power BI Desktop.
-   Optional Streamlit UI.

Initially, Docker Compose may run only PostgreSQL. Containerize the
application after the local workflow is stable.

### Example `.env.example`

``` dotenv
APP_ENV=development
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/supplychainiq
WEATHER_API_BASE_URL=https://api.open-meteo.com
LOG_LEVEL=INFO
SHIPMENT_INACTIVITY_HOURS=6
SHIPMENT_OVERDUE_GRACE_HOURS=0
```

Never commit actual credentials or `.env`.

### Process responsibilities

  Process               Responsibility
  --------------------- ----------------------------------
  API server            REST endpoints
  Event simulator       Generates sample events
  Ingestion command     Loads historical files
  Weather job           Retrieves contextual weather
  Monitoring job        Evaluates periodic rules
  ML training command   Trains and evaluates model
  Prediction job/API    Generates and stores predictions
  Power BI Desktop      Reads reporting views

Manual commands or simple scheduling are sufficient for the MVP. Airflow
can be considered later if workflow dependencies justify it.

## 12. Future streaming architecture

After the MVP is stable, Kafka or Redpanda may be introduced:

``` mermaid
flowchart LR
    A[Event Producers] --> B[Kafka or Redpanda]
    B --> C[Python Consumer]
    C --> D[(PostgreSQL)]
    D --> E[Monitoring and Risk Services]
    E --> D
    D --> F[FastAPI and Power BI]
```

A broker decouples producers and consumers and supports durable event
delivery. The MVP can still demonstrate continuous event processing
through a Python producer and FastAPI. Describe actual latency and
delivery guarantees accurately.

## 13. Security and operational controls

### Security

-   Store credentials in environment variables.
-   Use parameterized SQL or SQLAlchemy.
-   Validate API input and request size.
-   Use separate application and read-only reporting roles where
    practical.
-   Do not expose PostgreSQL publicly.
-   Add authentication before public deployment.
-   Use public or synthetic data; do not commit confidential data.

### Logging

Record: - Ingestion run IDs and row counts. - Event IDs and processing
failures. - Validation errors. - Monitoring evaluations and alert
transitions. - Model version and prediction metadata.

Do not log secrets.

### Reliability

-   Use database transactions.
-   Make event ingestion idempotent.
-   Make external API failures visible.
-   Weather failure must not stop shipment ingestion.
-   Model unavailability must not stop rule-based monitoring.
-   Paginate large API responses.
-   Log sufficient context to diagnose failed jobs.

## 14. Testing architecture

### Unit tests

-   Data normalization and validation.
-   Shipment status transitions.
-   Alert thresholds and deduplication.
-   Supplier metrics.
-   Risk calculations.
-   ML feature construction and leakage exclusions.

### Integration tests

-   Database repositories.
-   Event ingestion and duplicate handling.
-   API-to-database workflows.
-   Alert persistence.
-   Reporting view calculations.

### Model tests

-   Reproducible training.
-   Consistent training/inference feature schema.
-   Exclusion of post-outcome fields.
-   Evaluation metadata persistence.
-   Stable prediction output schema.

### End-to-end test

1.  Load a small known dataset.
2.  Create or select a sample shipment.
3.  Submit its lifecycle events.
4.  Trigger an inactivity or overdue condition.
5.  Verify alert persistence.
6.  Query shipment and alert APIs.
7.  Verify reporting-view results.

Use deterministic test fixtures, not random simulator output.

## 15. Suggested repository structure

``` text
supplychainiq/
├── app/
│   ├── api/
│   │   └── routes/
│   ├── core/
│   ├── db/
│   │   ├── models/
│   │   └── repositories/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── pipelines/
│   ├── ingestion/
│   ├── validation/
│   └── transformations/
├── event_simulator/
├── ml/
│   ├── features/
│   ├── training/
│   ├── evaluation/
│   └── artifacts/
├── sql/
│   ├── schema/
│   ├── migrations/
│   └── reporting_views/
├── dashboards/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── end_to_end/
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
├── docs/
├── scripts/
├── .env.example
├── .gitignore
├── requirements.txt
├── docker-compose.yml
└── README.md
```

The coding assistant may refine the layout but must preserve separation
between API, business services, persistence, ingestion, ML and tests.

## 16. Architecture decisions and trade-offs

  -----------------------------------------------------------------------------
  Area              MVP decision      Reason            Revisit when
  ----------------- ----------------- ----------------- -----------------------
  Application       Modular monolith  Simpler to build  Independent scaling is
                                      and debug         needed

  Database          PostgreSQL        Relational        A measured workload
                                      integrity and     requires another store
                                      analytical SQL    

  Event transport   FastAPI endpoint  Simple and        Throughput/decoupling
                                      testable          requires a broker

  Event history     Append-only       Auditability and  Retention or volume
                    records           replay            changes

  Current status    Derived field     Efficient         Consistency needs
                    plus event        operational       change
                    history           queries           

  ML                Baseline plus one Establish         Data justifies more
                    candidate         measurable value  complexity

  Dashboard         Power BI Desktop  Business          Sharing/embedding
                                      reporting         requirements emerge

  UI                Optional          Rapid prototype   Richer product UI is
                    Streamlit                           needed

  Orchestration     Scripts/simple    Avoid premature   Workflow complexity
                    scheduling        infrastructure    justifies Airflow

  Time-series       Deferred          PostgreSQL is     Measured workload
  extension                           sufficient        justifies TimescaleDB
                                      initially         
  -----------------------------------------------------------------------------

## 17. Implementation sequence and exit gates

### A --- Data feasibility

-   Inspect candidate dataset, license, columns, date coverage and
    quality.
-   Map actual fields to proposed entities.
-   Identify unsupported features.

**Exit gate:** No schema or model depends on assumed columns.

### B --- Database and ingestion

-   Implement schema and migrations.
-   Implement validation and idempotent loading.
-   Record ingestion and quality results.

**Exit gate:** Dataset loads repeatedly without unintended duplicates.

### C --- Event pipeline

-   Implement event schema and simulator.
-   Implement FastAPI event endpoint.
-   Persist event history and derive shipment status.

**Exit gate:** A sample shipment lifecycle is reproducible and
auditable.

### D --- Monitoring and risk

-   Implement overdue and inactivity rules.
-   Implement alert lifecycle and deduplication.
-   Implement supplier metrics and explainable risk assessments.

**Exit gate:** Alerts can be traced to data and rules.

### E --- ML and reporting

-   Build leakage-aware training data.
-   Train and evaluate a baseline.
-   Persist prediction metadata.
-   Build SQL reporting views and Power BI reports.

**Exit gate:** Predictions and dashboard metrics are reproducible and
documented.

### F --- Hardening

-   Complete tests and error handling.
-   Document setup.
-   Run end-to-end demonstration.
-   Record limitations.

**Exit gate:** A new developer can reproduce the demonstration from the
repository instructions.

## 18. Open technical questions

Resolve these from evidence during implementation:

1.  Which historical dataset will be used, and what is its license?
2.  Does it contain scheduled and actual delivery timestamps?
3.  Are supplier identifiers reliable?
4.  Are inventory records available?
5.  Are route coordinates available, or only location names?
6.  At what point should a delay prediction be made?
7.  What inactivity threshold is suitable for the demonstration?
8.  Can weather locations be defensibly mapped to shipment locations?
9.  Should Power BI use Import mode or DirectQuery?
10. Which requirements can be supported by the actual data?

Do not resolve missing information by fabricating records or claims.

## 19. Final architecture definition

SupplyChainIQ is a Python modular monolith backed by PostgreSQL.
Historical records enter through repeatable ETL pipelines. Shipment
activity is represented as append-only events accepted through FastAPI
and generated by a clearly labeled simulator for the MVP. Monitoring
services derive shipment state, evaluate operational rules and create
traceable alerts. Analytics and ML components calculate supplier
performance and delay predictions. Power BI reads curated PostgreSQL
views to present operational insights.

The architecture prioritizes a reliable, explainable and reproducible
path from source data to validated records, events, risk signals, alerts
and business decisions. Streaming brokers, workflow orchestration,
time-series extensions and cloud deployment are future enhancements,
introduced only when justified by demonstrated requirements.

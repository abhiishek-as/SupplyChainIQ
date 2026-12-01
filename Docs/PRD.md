# Product Requirements Document (PRD)

## SupplyChainIQ --- Supply Chain Disruption & Risk Intelligence Platform

**Document version:** 1.0\
**Status:** Initial product specification\
**Product type:** Data engineering, operational analytics and
decision-support application\
**Primary users:** Supply chain analysts, logistics coordinators,
procurement teams and warehouse managers

------------------------------------------------------------------------

## 1. Product Overview

### 1.1 Product summary

SupplyChainIQ is a supply chain monitoring and risk intelligence
platform that helps businesses understand shipment performance, identify
potential disruptions, assess supplier reliability and recognize
inventory risks.

The platform combines historical supply-chain data with continuously
generated shipment events and external contextual data such as weather
observations. Python processes and validates the data, PostgreSQL stores
operational and historical records, analytical models estimate risk, and
Power BI presents operational insights.

The product is intended to move supply-chain monitoring from a largely
reactive process toward earlier identification of potential problems and
better-informed operational decisions.

### 1.2 Product vision

Provide a practical, explainable control tower that turns fragmented
shipment, supplier, inventory and disruption data into timely
operational signals.

### 1.3 Core value proposition

SupplyChainIQ should help a user answer:

1.  Which shipments are delayed or at risk of being delayed?
2.  What factors are contributing to the risk?
3.  Which suppliers consistently perform poorly?
4.  Which warehouses or products may face a stock-out?
5.  Which disruptions need attention first?
6.  What action should an operations user consider?

The product is a decision-support system. It must not claim to control
shipments, guarantee delivery outcomes or replace decisions made by
logistics professionals.

------------------------------------------------------------------------

## 2. Problem Statement

Supply-chain operations depend on interconnected suppliers, shipments,
routes, warehouses and inventory. A disruption in one part of the
network can cause late deliveries, stock shortages, increased costs and
customer dissatisfaction.

Smaller organizations may rely on spreadsheets, delayed status updates
and separate information sources. This makes it difficult to see
emerging risks across the operation.

SupplyChainIQ addresses this problem by bringing relevant operational
records into one data model, monitoring shipment events, calculating
explainable risk indicators and presenting actionable information
through an application and analytics dashboard.

------------------------------------------------------------------------

## 3. Goals and Success Criteria

### 3.1 Product goals

-   Consolidate shipment, supplier, warehouse, inventory and disruption
    information.
-   Maintain a traceable history of shipment status events.
-   Identify delayed, stalled and potentially disrupted shipments.
-   Estimate delivery-delay risk using historical data.
-   Assess supplier performance using measurable indicators.
-   Highlight inventory that may be insufficient for expected demand or
    delayed replenishment.
-   Provide understandable reasons behind risk scores and alerts.
-   Present operational KPIs and trends through Power BI.
-   Provide a reproducible local development and demonstration
    environment.

### 3.2 MVP success criteria

The MVP will be considered successful when:

-   The application can load a documented historical dataset into
    PostgreSQL.
-   Data validation detects malformed, missing or duplicate records.
-   A shipment event generator can create realistic events and persist
    them.
-   Shipment status is derived from its event history.
-   The system can flag shipments that exceed configurable inactivity or
    delay thresholds.
-   A baseline delay-prediction model can be trained and evaluated using
    a time-aware or otherwise leakage-conscious split.
-   Supplier performance metrics and risk indicators can be calculated.
-   The application exposes shipment, supplier, inventory and alert
    information through API endpoints.
-   Power BI can connect to PostgreSQL and display agreed KPIs.
-   A user can trace an alert to the records and factors that caused it.
-   The project can be started locally using documented setup
    instructions.

### 3.3 Non-goals

The MVP will not:

-   Connect to private carrier or enterprise resource-planning systems.
-   Claim to provide genuine GPS tracking of physical shipments.
-   Execute real shipment rerouting or supplier purchases.
-   Guarantee that a predicted delay will occur.
-   Make autonomous procurement or inventory decisions.
-   Provide a production-grade multi-tenant SaaS service.
-   Depend on paid APIs or cloud infrastructure to demonstrate its core
    workflow.

------------------------------------------------------------------------

## 4. Target Users and Main Use Cases

### 4.1 Supply-chain analyst

Needs to monitor shipment performance, identify patterns and investigate
delays.

**Primary actions:** - View shipment KPIs. - Filter shipments by status,
supplier, destination and risk. - Inspect a shipment's event timeline. -
Review delay predictions and contributing factors. - Export or analyze
operational data.

### 4.2 Logistics coordinator

Needs to identify shipments requiring attention.

**Primary actions:** - View active alerts. - Prioritize high-risk
shipments. - Inspect recent shipment events. - Acknowledge or resolve
alerts. - Add an operational note or resolution reason.

### 4.3 Procurement or supplier manager

Needs to understand supplier reliability.

**Primary actions:** - Compare supplier on-time performance. - Review
average delay and cancellation rates. - Identify repeated supplier
issues. - Inspect the evidence behind supplier risk indicators.

### 4.4 Warehouse manager

Needs to identify possible stock shortages.

**Primary actions:** - View inventory by warehouse and product. -
Identify low-stock items. - See inbound shipments associated with
replenishment. - Review potential stock-out exposure.

------------------------------------------------------------------------

## 5. Product Scope and Priorities

Requirements are grouped by delivery priority.

-   **P0 --- MVP:** Essential for a complete, demonstrable first
    version.
-   **P1 --- Enhancement:** Valuable after the MVP works end-to-end.
-   **P2 --- Future:** Optional advanced capability.

### 5.1 P0 --- MVP features

1.  Historical dataset ingestion.
2.  Data cleaning and validation.
3.  PostgreSQL relational schema.
4.  Shipment and supplier views.
5.  Shipment event ingestion and event generator.
6.  Shipment status and delay monitoring.
7.  Rule-based disruption alerts.
8.  Supplier performance metrics.
9.  Baseline shipment delay prediction.
10. FastAPI endpoints.
11. Power BI operational dashboard.
12. Setup instructions, tests and project documentation.

### 5.2 P1 --- Enhancements

-   Weather API integration for selected shipment locations.
-   Explainable shipment risk scoring combining operational signals.
-   Inventory stock-out risk calculations.
-   Alert acknowledgement and resolution workflow.
-   Streamlit operations interface.
-   Scheduled ingestion and model refresh.
-   Geospatial route or location visualization.
-   Model monitoring and prediction history.

### 5.3 P2 --- Advanced extensions

-   Kafka or Redpanda event streaming.
-   TimescaleDB for high-volume time-series data, if justified.
-   More advanced delay models and model comparison.
-   Route disruption analysis using external transport data.
-   Role-based access control.
-   Cloud deployment and CI/CD.
-   Integration with real carrier or ERP APIs where access is available.

**Scope rule:** Do not add Kafka, complex microservices or cloud
deployment before the basic end-to-end workflow is working. The first
version should use a Python event producer and a reliable
PostgreSQL-backed event pipeline.

------------------------------------------------------------------------

## 6. Functional Requirements

### FR-01: Historical data ingestion

The system shall: - Accept a documented CSV dataset containing
historical supply-chain or shipment records. - Validate required columns
and data types. - Normalize dates, categories, identifiers and numeric
values. - Record ingestion metadata, including source name, run time,
row counts and validation results. - Detect duplicate records using a
documented business key where possible. - Preserve source data or an
auditable raw representation. - Load cleaned records into PostgreSQL
using repeatable, idempotent ingestion logic.

**Acceptance criteria:** - Re-running an ingestion does not create
unintended duplicate business records. - Invalid records are logged or
quarantined rather than silently discarded. - An ingestion summary
reports rows read, accepted, rejected and inserted or updated.

### FR-02: Core relational data model

The system shall store at least: - Suppliers - Products - Warehouses -
Routes or route segments, where available - Shipments - Shipment
events - Inventory snapshots - Risk assessments - Alerts - Data
ingestion runs

Foreign keys and appropriate constraints shall maintain referential
integrity.

### FR-03: Shipment event processing

The system shall: - Accept shipment events from a Python event generator
and an API endpoint. - Support event types such as `CREATED`,
`PICKED_UP`, `IN_TRANSIT`, `DELAY_REPORTED`, `WEATHER_RISK`,
`ARRIVED_AT_WAREHOUSE` and `DELIVERED`. - Store each event with a unique
identifier, shipment identifier, event type, event timestamp, ingestion
timestamp, location if known and event payload. - Reject or safely
handle duplicate event identifiers. - Derive current shipment status
from valid event history. - Retain event history for audit and analysis.

**Acceptance criteria:** - A user can inspect a shipment's ordered event
timeline. - Duplicate event submissions do not create duplicate
events. - The current status is consistent with the accepted event
history. - Out-of-order event arrival is handled without corrupting the
timeline.

### FR-04: Shipment monitoring

The system shall: - List shipments with current status, origin,
destination, supplier, expected delivery date and risk level. - Filter
shipments by status, supplier, destination and date range. - Identify
shipments that are overdue. - Identify shipments with no recent event
beyond a configurable inactivity threshold. - Display the latest known
event and the time since that event.

**Acceptance criteria:** - Thresholds are configurable and documented. -
Overdue and inactive shipments can be distinguished. - The user can open
a shipment and inspect its event history.

### FR-05: Disruption detection and alerts

The MVP shall use transparent rules to identify operational exceptions,
including: - Expected delivery date has passed and shipment is not
delivered. - No shipment event has arrived within the configured
inactivity period. - A shipment has an explicit delay event. - A
supplier's performance falls below a configured threshold.

P1 may add weather-related risk and inventory exposure.

Each alert shall include: - Alert identifier - Alert type and severity -
Related shipment, supplier or warehouse where applicable - Detection
timestamp - Reason or triggering rule - Supporting values - Status such
as `OPEN`, `ACKNOWLEDGED` or `RESOLVED` - Resolution note and timestamp
when resolved

**Acceptance criteria:** - Alerts can be traced to a rule and supporting
records. - Repeated processing does not create uncontrolled duplicate
active alerts for the same condition. - Alert lifecycle changes are
persisted.

### FR-06: Supplier performance and risk

The system shall calculate supplier indicators such as: - Total
shipments - Delivered shipments - On-time delivery rate - Average
delivery delay - Late shipment rate - Cancellation rate, if the dataset
supports it - Recent performance trend

A supplier risk indicator may be derived from normalized metrics and a
documented weighting method.

**Acceptance criteria:** - Metrics are calculated from clearly defined
records and date windows. - Suppliers with insufficient observations are
marked as having limited evidence rather than assigned misleading
certainty. - The risk calculation is documented and explainable.

### FR-07: Delivery-delay prediction

The MVP shall include a baseline machine-learning model that estimates
the probability or class of a shipment being delayed.

Candidate features may include: - Supplier historical performance,
calculated only from information available before the prediction time. -
Shipping mode or service level. - Origin and destination attributes, if
available. - Order and shipment dates. - Historical route performance,
if available. - Shipment progress information available at prediction
time.

The target label must be defined from historical actual and scheduled
delivery dates.

**Requirements:** - Establish a simple baseline before trying more
complex algorithms. - Compare at least a simple baseline and one
tree-based model where the dataset supports it. - Prevent target
leakage, especially from actual delivery dates or post-outcome fields. -
Use a time-based split when the data supports it; otherwise explain the
limitations of the split. - Report suitable metrics such as precision,
recall, F1 and ROC-AUC, with class balance. - Save the model and
preprocessing pipeline. - Store prediction timestamp, model version,
predicted probability and relevant shipment identifier.

**Important limitation:** A model trained on a public historical dataset
may not generalize to a real company's operations. The UI and
documentation must disclose the dataset and evaluation limitations.

### FR-08: Weather context integration (P1)

The system may retrieve weather observations or forecasts from a
documented weather API for selected locations.

It shall: - Store source, location, observation or forecast time and
retrieved values. - Record API retrieval failures and stale data. -
Associate weather context with a shipment only when a defensible
location and time relationship exists. - Treat weather as a risk signal,
not proof that a shipment is delayed.

### FR-09: Inventory risk (P1)

Where sufficient inventory and demand data exists, the system may: -
Calculate available stock. - Compare stock with a defined reorder
threshold or demand estimate. - Identify products at risk of
stock-out. - Identify inbound shipments expected to replenish those
products. - Estimate the operational exposure if replenishment is
delayed.

If the source dataset lacks reliable inventory history or demand data,
this feature must use a separately documented sample dataset or remain
out of scope. It must not imply that missing data was observed.

### FR-10: API and application interface

FastAPI shall expose documented endpoints for: - Health check - Shipment
list and detail - Shipment event history - Event ingestion - Supplier
list and performance - Inventory summary, if implemented - Active alerts
and alert details - Alert acknowledgement and resolution - Risk
assessment and prediction history

Endpoints shall validate inputs and return consistent error responses.

### FR-11: Power BI reporting

Power BI shall connect to PostgreSQL and provide an operational
dashboard containing:

**Overview** - Total shipments - Delivered shipments - In-transit
shipments - Delayed shipments - On-time delivery rate - Open
high-severity alerts

**Shipment performance** - Delivery status distribution - Delay trends
over time - Average delay by shipping mode or route, where available -
Shipment filters

**Supplier performance** - On-time delivery rate by supplier - Average
delay by supplier - Supplier shipment volume - Supplier risk category

**Risk and disruption** - Risk distribution - Active alerts by type and
severity - Delay prediction distribution - Disruption trends over time

Measures must have documented definitions. Power BI should report
persisted, reproducible metrics rather than relying on manually entered
dashboard values.

------------------------------------------------------------------------

## 7. Data Requirements and Data Strategy

### 7.1 Data source strategy

Use a combination of:

1.  **Historical public dataset:** A supply-chain dataset such as DataCo
    Smart Supply Chain, subject to checking its schema, license,
    provenance and suitability.
2.  **Simulated event stream:** A Python producer that generates
    plausible shipment lifecycle events based on historical records or a
    documented synthetic scenario.
3.  **External weather source:** Open-Meteo or another documented API
    for selected locations, subject to its usage terms and available
    data.

### 7.2 Data integrity principles

-   Clearly label historical, live API and simulated data.
-   Do not represent simulated GPS or shipment events as real tracking.
-   Preserve source identifiers where possible.
-   Store event time separately from ingestion time.
-   Document missing fields and assumptions.
-   Do not invent supplier, route or inventory facts that the source
    does not contain.
-   Keep dataset license and attribution information in the repository.

### 7.3 Dataset evaluation checklist

Before committing to a dataset, verify: - It contains usable shipment or
order identifiers. - It includes scheduled and actual delivery
information, or a defensible delay label. - It contains supplier
information or a suitable equivalent. - Its date fields are
understandable. - It has enough records for meaningful analysis. - Its
license permits the intended use. - Its limitations can be explained.

If the selected dataset does not support a feature, reduce that
feature's scope rather than fabricate historical evidence.

------------------------------------------------------------------------

## 8. Proposed Technical Architecture

### 8.1 Logical data flow

1.  Historical CSV and external API data enter the ingestion layer.
2.  Python validates, cleans and transforms incoming data.
3.  Cleaned entities and ingestion metadata are written to PostgreSQL.
4.  A Python event producer generates shipment lifecycle events.
5.  FastAPI accepts events and validates requests.
6.  The event processor persists events and updates derived shipment
    state.
7.  Monitoring rules identify operational exceptions and create alerts.
8.  Analytics and ML jobs calculate supplier metrics, delay predictions
    and risk assessments.
9.  Power BI queries PostgreSQL for reporting.
10. A lightweight application interface may expose operational
    workflows.

### 8.2 Initial architecture choice

Use a modular monolith for the MVP: - One Python codebase. - Separate
modules for ingestion, database access, event processing, risk analysis,
ML and API routes. - One PostgreSQL database. - A separate process for
the event generator and scheduled jobs.

Do not start with microservices. Introduce a message broker only after
the simpler event pipeline is tested and its limitations are understood.

### 8.3 Suggested repository structure

``` text
supplychainiq/
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
├── pipelines/
│   ├── ingestion/
│   ├── validation/
│   └── transformations/
├── event_simulator/
├── ml/
│   ├── training/
│   ├── evaluation/
│   └── artifacts/
├── sql/
│   ├── schema/
│   ├── views/
│   └── analytics/
├── dashboards/
├── tests/
├── docs/
├── scripts/
├── .env.example
├── .gitignore
├── requirements.txt
├── docker-compose.yml
└── README.md
```

The final structure may be adjusted during implementation, but modules
should remain logically separated.

------------------------------------------------------------------------

## 9. Non-Functional Requirements

### Reliability

-   Database writes must use transactions where appropriate.
-   Event ingestion must be idempotent.
-   Failures must be logged with useful context.
-   API and external-source failures must not silently corrupt stored
    data.

### Performance

-   Use indexes for frequently filtered and joined columns.
-   Paginate potentially large API responses.
-   Avoid loading the entire event history for ordinary list views.
-   Measure query performance before adding unnecessary infrastructure.
-   Partition large event tables only when justified by volume and
    measured performance.

### Security

-   Store credentials in environment variables, never in source control.
-   Use parameterized SQL or ORM query parameters.
-   Validate API inputs.
-   Restrict database privileges appropriately.
-   Do not expose database credentials in the frontend or dashboard
    files.
-   Use synthetic or public data; do not upload confidential business
    data.

### Maintainability

-   Use clear module boundaries and naming.
-   Add tests for ingestion, event handling, rules and core
    calculations.
-   Document setup and configuration.
-   Pin or constrain dependency versions.
-   Keep model training reproducible with recorded configuration and
    random seeds where applicable.

### Explainability

-   Every risk score must have a documented calculation.
-   Every alert must include its trigger and supporting evidence.
-   Predictions must be distinguishable from observed facts.
-   Users must be able to identify stale or missing source data.

------------------------------------------------------------------------

## 10. Key Metrics and Definitions

Definitions must be implemented consistently in Python, SQL and Power
BI.

-   **On-time delivery rate:** Delivered shipments whose actual delivery
    timestamp is on or before the expected delivery timestamp, divided
    by eligible delivered shipments.
-   **Late shipment:** A shipment delivered after its expected delivery
    timestamp, or currently overdue and not delivered. Report historical
    late deliveries separately from currently overdue shipments.
-   **Average delay:** Average positive difference between actual and
    expected delivery timestamps for delivered late shipments.
-   **Shipment inactivity:** Time elapsed since the latest accepted
    shipment event.
-   **Supplier late rate:** Eligible late shipments divided by eligible
    shipments for that supplier.
-   **Open alert count:** Number of alerts whose status is `OPEN` or
    `ACKNOWLEDGED`, with the exact convention documented.
-   **Predicted delay risk:** Model-estimated probability or category,
    not an observed delay.
-   **Supplier risk score:** A documented indicator based on available
    historical supplier performance, not an externally validated credit
    or financial rating.

Do not combine shipments with missing or invalid timestamps into metric
denominators without an explicit policy.

------------------------------------------------------------------------

## 11. Testing and Acceptance Plan

### Data pipeline tests

-   Valid input loads successfully.
-   Missing required columns fail with a clear error.
-   Invalid dates and numeric fields are handled explicitly.
-   Duplicate ingestion does not create duplicate business records.
-   Rejected records are traceable.

### Database tests

-   Foreign-key constraints work.
-   Unique event identifiers prevent duplicate events.
-   Important queries return correct results on known test fixtures.
-   Transactions roll back correctly after failures.

### Event-processing tests

-   Valid events are stored.
-   Duplicate events are handled safely.
-   Out-of-order events do not corrupt the timeline.
-   Shipment status follows documented transition rules.
-   Inactivity and overdue rules create expected alerts.

### ML tests

-   Training and evaluation data are separated correctly.
-   Leakage-prone fields are excluded.
-   Metrics are calculated and recorded.
-   Predictions can be reproduced from the saved pipeline.
-   Model limitations are documented.

### API tests

-   Valid requests return expected responses.
-   Invalid requests return appropriate client errors.
-   Missing resources return not-found responses.
-   Database or dependency failures are handled safely.

### Dashboard tests

-   Dashboard totals reconcile with SQL queries.
-   Filters behave as expected.
-   Metric definitions match the documented definitions.
-   Empty or missing data is displayed clearly.

------------------------------------------------------------------------

## 12. Risks, Assumptions and Mitigations

  -----------------------------------------------------------------------
  Risk or assumption                  Mitigation
  ----------------------------------- -----------------------------------
  Public dataset lacks fields needed  Inspect schema first; reduce scope
  for every feature                   or use clearly labeled
                                      supplementary data

  Dataset is old or not               Disclose source and date range;
  representative of current           avoid claims of real-world
  operations                          generalization

  Simulated events look like genuine  Label all simulated events clearly
  tracking                            in the UI and documentation

  Weather does not prove a shipment   Use weather as contextual risk, not
  is delayed                          causal evidence

  ML model learns leakage from        Define prediction time and exclude
  post-delivery fields                unavailable-at-prediction features

  Small dataset produces unreliable   Show sample sizes and mark
  supplier scores                     low-evidence scores

  Kafka increases setup complexity    Defer Kafka until the Python event
                                      pipeline works

  Power BI refresh or licensing       Develop locally with Power BI
  limitations                         Desktop and document sharing
                                      requirements
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 13. Delivery Plan

### Phase 0 --- Feasibility and data audit

-   Inspect candidate datasets.
-   Confirm license, columns, date coverage and data quality.
-   Map available fields to product requirements.
-   Finalize MVP scope based on actual data.

**Exit condition:** A dataset suitability report and approved field
mapping exist.

### Phase 1 --- Foundation and database

-   Create repository and Python environment.
-   Set up PostgreSQL.
-   Design schema and migrations.
-   Implement data ingestion and validation.

**Exit condition:** Historical data loads repeatably into PostgreSQL.

### Phase 2 --- Events and monitoring

-   Implement event generator.
-   Implement event ingestion API.
-   Store and query event history.
-   Derive shipment status.
-   Implement overdue and inactivity alerts.

**Exit condition:** A complete simulated shipment lifecycle can be
demonstrated and audited.

### Phase 3 --- Analytics and ML

-   Implement supplier metrics.
-   Define and train a baseline delay model.
-   Evaluate the model and document limitations.
-   Persist prediction and risk assessment records.

**Exit condition:** Risk outputs can be reproduced and explained.

### Phase 4 --- API and dashboard

-   Complete core API endpoints.
-   Connect Power BI to PostgreSQL.
-   Build overview, shipment and supplier reports.
-   Validate dashboard metrics against SQL.

**Exit condition:** A user can inspect operational performance and trace
an alert to its evidence.

### Phase 5 --- Hardening and presentation

-   Add tests and error handling.
-   Improve documentation.
-   Prepare sample scenarios.
-   Record a demonstration workflow.
-   Document limitations and future extensions.

**Exit condition:** A new developer can run the project using the README
and reproduce the demonstration.

------------------------------------------------------------------------

## 14. Demonstration Scenario

The final demonstration should show one understandable end-to-end
scenario:

1.  Load historical shipment and supplier data.
2.  Start the application and event simulator.
3.  Show a shipment progressing through its event lifecycle.
4.  Generate a delay or inactivity condition.
5.  Show the resulting alert and its evidence.
6.  Inspect the shipment's event timeline through the API or
    application.
7.  Show the shipment's predicted delay risk, clearly labeled as a model
    output.
8.  Open Power BI and show how the incident affects operational KPIs.
9.  Inspect supplier performance and explain the relevant metrics.
10. Show how an operations user acknowledges or resolves the alert.

The demonstration must use labeled sample or simulated events and must
not imply that a real shipment was tracked.

------------------------------------------------------------------------

## 15. Definition of Done

The MVP is complete when:

-   [ ] The repository has a documented setup process.
-   [ ] PostgreSQL schema and migrations are included.
-   [ ] A suitable dataset and its license are documented.
-   [ ] Historical data ingestion is repeatable and validated.
-   [ ] Shipment event history is persisted and queryable.
-   [ ] Simulated event generation works.
-   [ ] Shipment status and monitoring rules work.
-   [ ] Alerts are traceable and have a basic lifecycle.
-   [ ] Supplier metrics are implemented and tested.
-   [ ] A baseline delay model is evaluated without known target
    leakage.
-   [ ] FastAPI exposes the core workflows.
-   [ ] Power BI dashboards reconcile with database metrics.
-   [ ] Tests cover critical data and event workflows.
-   [ ] Simulated, historical, API-derived and predicted data are
    clearly distinguished.
-   [ ] Known limitations and future work are documented.

------------------------------------------------------------------------

## 16. Guidance for AI-Assisted Development

This project may be implemented with an AI coding assistant, but
implementation must follow the PRD rather than inventing features or
data.

The coding assistant should:

1.  Read this PRD before making code changes.
2.  Inspect the actual dataset before designing transformations or ML
    features.
3.  Work in small, testable milestones.
4.  Explain the purpose of each major file and architectural decision.
5.  Never fabricate API responses, dataset columns, model metrics or
    successful test results.
6.  Keep secrets out of source control.
7.  Add tests alongside core functionality.
8.  Run tests and report actual results after each milestone.
9.  Update documentation when behavior or architecture changes.
10. Ask before introducing major infrastructure or expanding the MVP.

**Implementation principle:** Build a working, explainable end-to-end
system first. Add complexity only when it solves a demonstrated
requirement.

------------------------------------------------------------------------

## 17. Initial Technical Decisions

  -----------------------------------------------------------------------
  Area                                Initial decision
  ----------------------------------- -----------------------------------
  Language                            Python 3.12

  Database                            PostgreSQL

  Backend                             FastAPI

  Data processing                     Pandas and NumPy

  ML                                  Scikit-learn baseline models

  Dashboard                           Power BI Desktop

  Weather source                      Open-Meteo, subject to API terms
                                      and suitability

  Event ingestion                     Python event producer + FastAPI

  ORM / database access               SQLAlchemy

  Testing                             Pytest

  Packaging                           Docker Compose for local
                                      dependencies

  Version control                     Git and GitHub

  Streaming broker                    Deferred; Kafka/Redpanda is a later
                                      extension

  User interface                      Optional Streamlit operations
                                      interface after core workflows
  -----------------------------------------------------------------------

**Final product principle:** SupplyChainIQ must demonstrate a complete
and traceable path from source data to validated records, operational
events, risk signals, alerts and business decisions. A dashboard alone
does not satisfy the product requirements.

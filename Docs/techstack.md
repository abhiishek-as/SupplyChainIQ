# SupplyChainIQ --- Technology Stack

**Document version:** 1.0\
**Status:** Initial technology selection\
**Related documents:** `PRD_SupplyChainIQ.md`, `architecture.md`\
**Target:** Final-year engineering portfolio project; local-first MVP
with optional advanced extensions

------------------------------------------------------------------------

## 1. Technology Overview

SupplyChainIQ uses a Python-centered stack for data ingestion, event
processing, analytics and machine learning; PostgreSQL for operational
persistence; FastAPI for backend APIs; and Power BI for business
intelligence.

The stack is intentionally practical and achievable on a student
development machine. The MVP avoids unnecessary distributed
infrastructure. Kafka, Airflow, TimescaleDB and cloud deployment are
optional extensions after the core system works.

  -----------------------------------------------------------------------
  Layer             Technology        MVP status        Main purpose
  ----------------- ----------------- ----------------- -----------------
  Programming       Python 3.12       Required          Application, ETL,
  language                                              analytics, ML

  Database          PostgreSQL        Required          Operational and
                                                        historical data

  Backend API       FastAPI           Required          REST API and
                                                        event ingestion

  ORM / database    SQLAlchemy 2.x    Required          Database models
  access                                                and transactions

  Database driver   Psycopg 3         Required          PostgreSQL
                                                        connectivity

  Data processing   Pandas, NumPy     Required          Cleaning and
                                                        transformation

  Validation        Pydantic          Required          API and
                                                        configuration
                                                        validation

  Machine learning  Scikit-learn      Required for ML   Delay prediction
                                      phase             and anomaly
                                                        detection

  Model persistence Joblib            Required for ML   Save/load trained
                                      phase             pipelines

  BI dashboard      Power BI Desktop  Required          Operational
                                                        reporting

  API testing       Swagger UI, HTTP  Required          API verification
                    client                              

  Automated testing Pytest            Required          Unit and
                                                        integration tests

  Version control   Git, GitHub       Required          Source control
                                                        and collaboration

  Containers        Docker, Docker    Recommended       Reproducible
                    Compose                             local services

  Operational UI    Streamlit         Optional          Lightweight
                                                        analyst interface

  Weather data      Open-Meteo API    Optional P1       External weather
                                                        context

  Event broker      Kafka or Redpanda Advanced          Decoupled event
                                      extension         streaming

  Workflow          Apache Airflow    Advanced          Scheduled and
  orchestration                       extension         dependent
                                                        pipelines

  Time-series       TimescaleDB       Advanced          High-volume
  extension                           extension         time-series
                                                        workloads
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 2. Core Stack --- Required for MVP

### 2.1 Python 3.12

**Role:** Main development language.

Used for: - Historical data ingestion and transformation. - Data
validation and quality checks. - Shipment event simulation. - Business
rules and alert generation. - Supplier performance calculations. - Delay
prediction and anomaly detection. - Weather API integration. - FastAPI
backend services.

Recommended packages:

  Package                 Purpose
  ----------------------- -----------------------------------
  `pandas`                Tabular data processing
  `numpy`                 Numerical operations
  `requests` or `httpx`   External API requests
  `scikit-learn`          ML models and evaluation
  `joblib`                Model serialization
  `pydantic`              Data and configuration validation
  `python-dotenv`         Local environment configuration
  `pytest`                Automated tests

Use a virtual environment and pin compatible dependency versions in
`requirements.txt`.

### 2.2 PostgreSQL

**Role:** Primary relational database and system of record.

Stores: - Suppliers and products. - Warehouses and shipments. - Shipment
event history. - Inventory snapshots, if available. - Weather
observations, if integrated. - Risk assessments and model predictions. -
Alerts and alert lifecycle. - Ingestion runs and data-quality results.

PostgreSQL capabilities to demonstrate:

  Capability                 Project use
  -------------------------- -------------------------------------------
  Primary and foreign keys   Referential integrity
  Unique constraints         Prevent duplicate source and event IDs
  Transactions               Reliable event and alert writes
  Joins                      Combine shipment, supplier and event data
  Window functions           Supplier rankings and delivery trends
  CTEs                       Readable analytical queries
  Indexes                    Improve shipment and event lookups
  Views                      Curated Power BI reporting layer
  JSONB                      Store source-specific event evidence
  EXPLAIN / ANALYZE          Query performance investigation

Do not add indexes, partitioning or database extensions without a
measured need.

### 2.3 FastAPI

**Role:** Backend REST API and event-ingestion interface.

Responsibilities: - Accept shipment events. - Expose shipment and
supplier information. - Expose alerts and risk assessments. - Support
alert acknowledgement and resolution. - Validate requests and
responses. - Provide OpenAPI documentation.

Recommended packages: - `fastapi` - `uvicorn[standard]` - `pydantic` -
`httpx` for API tests

Keep route handlers thin. Put business rules in service modules.

### 2.4 SQLAlchemy 2.x and Psycopg 3

**Role:** Database access from Python.

-   SQLAlchemy models represent relational entities.
-   SQLAlchemy sessions manage database transactions.
-   Psycopg 3 provides PostgreSQL connectivity.
-   Alembic may be added for versioned schema migrations.

Use parameterized queries or ORM expressions. Do not build SQL by
concatenating untrusted input.

### 2.5 Pandas and NumPy

**Role:** ETL and analytical processing.

Pandas: - Read CSV datasets. - Normalize columns and types. - Parse
dates and timestamps. - Identify missing and duplicate records. - Build
analytical features. - Calculate supplier and shipment metrics.

NumPy: - Numerical transformations. - Vectorized calculations. -
Supporting model feature preparation.

Keep large transformations efficient and avoid repeatedly loading
unnecessary data into memory.

### 2.6 Scikit-learn

**Role:** Baseline machine-learning implementation.

Initial model candidates:

  -----------------------------------------------------------------------
  Problem                             Candidate approach
  ----------------------------------- -----------------------------------
  Delivery delay prediction           Logistic Regression baseline;
                                      Random Forest candidate

  Shipment anomaly detection          Isolation Forest, if suitable event
                                      features exist

  Supplier segmentation               Clustering as an optional analysis,
                                      not a required risk score
  -----------------------------------------------------------------------

Required ML practices: - Define the target label from verified
historical data. - Define when a prediction is intended to be made. -
Exclude post-outcome and target-leaking features. - Split data
appropriately, preferably by time. - Compare against a simple
baseline. - Report precision, recall, F1, ROC-AUC and class balance as
appropriate. - Persist preprocessing and model together in a
reproducible pipeline. - Record model version and training metadata.

Do not promise a particular accuracy before training and evaluating on
suitable data.

### 2.7 Power BI Desktop

**Role:** Business intelligence and reporting.

Connect to PostgreSQL through curated SQL views or reporting tables.

Planned report pages: 1. Executive overview. 2. Shipment operations. 3.
Supplier performance. 4. Risk and disruptions.

Use DAX for measures such as on-time delivery rate, delayed shipment
count and open alert count. Document metric definitions and validate
dashboard totals against SQL.

Power BI Desktop is suitable for local development. Publishing,
scheduled refresh and sharing through Power BI Service may require
additional licensing and configuration.

------------------------------------------------------------------------

## 3. Supporting Development Tools

### 3.1 VS Code

Recommended editor for Python, SQL, Markdown and configuration files.

Useful extensions: - Python - Pylance - PostgreSQL or SQL client
extension - Docker - GitLens (optional) - Markdown preview

Extensions are developer conveniences, not runtime dependencies.

### 3.2 Git and GitHub

Use Git for: - Version control. - Feature branches where useful. -
Meaningful commits. - Tracking changes to code and documentation.

The repository should include: - `README.md` - `PRD_SupplyChainIQ.md` -
`architecture.md` - `techstack.md` - `.env.example` - `.gitignore` -
Setup and testing instructions.

Do not commit: - `.env` - Passwords or API keys. - Large datasets unless
licensing and repository limits permit them. - Local virtual
environments. - Database dumps containing sensitive information. -
Unnecessary generated model artifacts.

### 3.3 Docker and Docker Compose

Recommended for running PostgreSQL consistently across machines.

Initial use: - Run PostgreSQL in a container. - Persist database files
using a named volume. - Configure credentials through environment
variables. - Add health checks. - Map the database port only as needed
for local development.

Do not containerize every component immediately. Start with the database
container and run Python locally. Add application containers after the
workflow is stable.

### 3.4 Pytest

Use Pytest for: - ETL validation tests. - Database repository tests. -
Event idempotency tests. - Shipment status transition tests. - Alert
rule and deduplication tests. - Supplier metric tests. - ML feature and
leakage checks. - API integration tests.

Tests should use deterministic fixtures and a separate test database.

------------------------------------------------------------------------

## 4. Optional and Advanced Technologies

These technologies are not required to complete the MVP. Add them only
after a working end-to-end version exists.

### 4.1 Open-Meteo API --- Optional P1

**Purpose:** Retrieve weather observations or forecasts for selected
locations.

Potential fields: - Temperature. - Precipitation. - Wind speed. -
Observation or forecast timestamp.

Use weather only when shipment location and time can be mapped
defensibly. Store provider and retrieval metadata. Review the provider's
current terms and usage limits before implementation.

Official documentation: https://open-meteo.com/

### 4.2 Streamlit --- Optional P1

**Purpose:** Lightweight operations interface.

Possible functions: - Search and filter shipments. - Inspect shipment
event history. - View active alerts. - Acknowledge or resolve alerts
through FastAPI. - Display risk factors and prediction metadata.

Power BI remains the main business reporting tool. Streamlit is an
operational interface, not a replacement for the database or API.

### 4.3 Kafka or Redpanda --- Advanced extension

**Purpose:** Decouple event producers from event consumers using a
message broker.

Possible future flow:

``` text
Event Simulator / Producers
          |
          v
    Kafka / Redpanda
          |
          v
     Python Consumer
          |
          v
      PostgreSQL
          |
          v
 Monitoring and Risk Services
```

Benefits: - Producer/consumer decoupling. - Durable event buffering. -
Multiple independent consumers. - Better support for higher event
throughput.

Costs: - Additional setup and operational complexity. - Topic, partition
and consumer-group configuration. - Delivery semantics and duplicate
handling must be designed. - More resource consumption on a student
laptop.

**Decision:** Defer until the FastAPI-based event pipeline is complete
and tested.

### 4.4 Apache Airflow --- Advanced extension

**Purpose:** Orchestrate scheduled and dependent workflows such as: -
Historical data ingestion. - Weather retrieval. - Supplier metric
refresh. - Model training and evaluation. - Scheduled prediction jobs.

Airflow is useful when workflows have dependencies, retries and
scheduling requirements. It is not necessary for the initial scripts and
small number of jobs.

### 4.5 TimescaleDB --- Advanced extension

**Purpose:** Add time-series capabilities to PostgreSQL for high-volume
timestamped records.

Potential use: - Large sensor/event histories. - Time-bucket
aggregations. - Retention policies. - Time-series query optimization.

**Decision:** Begin with standard PostgreSQL timestamp columns and
indexes. Evaluate TimescaleDB only if measured data volume and query
patterns justify it.

### 4.6 Great Expectations --- Optional data-quality enhancement

**Purpose:** Express reusable data-quality expectations for ingestion
datasets.

Potential checks: - Required columns exist. - Shipment identifiers are
not null. - Dates are within plausible ranges. - Quantities are
non-negative where applicable. - Categorical values belong to accepted
sets.

For the MVP, simple explicit Pandas/Python validation may be sufficient.
Add a dedicated validation framework if checks become numerous and
reusable.

------------------------------------------------------------------------

## 5. Recommended Version and Compatibility Policy

Use stable, mutually compatible releases at project setup time. Do not
blindly install the newest version of every package.

Recommended approach: 1. Use Python 3.12. 2. Create and activate a
virtual environment. 3. Install compatible versions of FastAPI,
SQLAlchemy, Psycopg, Pandas and Scikit-learn. 4. Record exact resolved
dependencies in a lock file or pinned requirements. 5. Verify the
environment with import checks and tests. 6. Upgrade dependencies
deliberately and rerun the test suite.

The following are major-version targets, not a claim that a particular
patch release is the latest:

  Component      Compatibility target
  -------------- -----------------------------------------------
  Python         3.12
  PostgreSQL     16 or 17, subject to local image availability
  FastAPI        Current stable compatible release
  SQLAlchemy     2.x
  Psycopg        3.x
  Pandas         Compatible stable release
  NumPy          Compatible stable release
  Scikit-learn   Compatible stable release
  Pytest         Current stable compatible release

Record actual installed versions in the repository documentation after
setup.

------------------------------------------------------------------------

## 6. Environment and Hardware Requirements

### Minimum practical development environment

-   Windows 11, Linux or macOS.
-   Python 3.12.
-   8 GB RAM for a modest local implementation.
-   A few GB of free storage for tools, database and datasets.
-   Internet connection for downloading dependencies and retrieving
    optional API data.

### Recommended

-   16 GB RAM.
-   SSD storage.
-   Docker Desktop or Docker Engine.
-   VS Code.
-   Power BI Desktop on Windows for dashboard development.

Kafka, Airflow and multiple containers can increase memory requirements
substantially. They are intentionally excluded from the initial setup.

------------------------------------------------------------------------

## 7. Proposed Python Dependencies

A starting dependency list:

``` text
fastapi
uvicorn[standard]
pydantic
pydantic-settings
sqlalchemy
psycopg[binary]
alembic
pandas
numpy
scikit-learn
joblib
requests
httpx
python-dotenv
pytest
pytest-cov
```

Notes: - This is a starting list, not a frozen lock file. - Pin tested
versions before final submission. - `alembic` is recommended for schema
migrations. - `httpx` supports API testing and asynchronous HTTP use. -
Add Streamlit only if the optional operations UI is selected. - Add
Great Expectations, Kafka clients or Airflow dependencies only when
their features are approved.

------------------------------------------------------------------------

## 8. Technology-to-Feature Mapping

  Product feature                    Main technologies
  ---------------------------------- -------------------------------
  Historical CSV ingestion           Python, Pandas
  Data validation                    Python, Pandas, Pydantic
  Relational data storage            PostgreSQL
  Shipment event ingestion           FastAPI, Pydantic, SQLAlchemy
  Event history and current status   PostgreSQL, Python
  Overdue and inactivity detection   Python, PostgreSQL
  Supplier performance               SQL, Pandas
  Delay prediction                   Scikit-learn, Pandas, Joblib
  Weather context                    Open-Meteo, Requests/HTTPX
  Risk and alert persistence         Python, PostgreSQL
  Operational API                    FastAPI
  Business intelligence              Power BI, SQL, DAX
  Optional operational UI            Streamlit
  Testing                            Pytest
  Local services                     Docker Compose
  Source control                     Git, GitHub

------------------------------------------------------------------------

## 9. Technology Selection Rationale

The selected stack is intended to demonstrate several complementary
engineering skills:

-   **Python** demonstrates application development, ETL, analytics and
    applied machine learning.
-   **PostgreSQL** demonstrates relational modeling, data integrity,
    analytical SQL and query optimization.
-   **FastAPI** demonstrates backend API design and service integration.
-   **Power BI** demonstrates business intelligence, KPI design and
    communication of operational insights.
-   **Docker** demonstrates reproducible local infrastructure.
-   **Git and testing** demonstrate maintainable software development
    practices.

The project should not be judged by the number of technologies used. It
should be judged by whether the selected technologies solve the stated
problem in a reliable, explainable and testable way.

------------------------------------------------------------------------

## 10. Final Stack Decision

### MVP --- Build these first

1.  Python 3.12
2.  PostgreSQL
3.  FastAPI
4.  SQLAlchemy 2.x and Psycopg 3
5.  Pandas and NumPy
6.  Scikit-learn
7.  Power BI Desktop
8.  Pytest
9.  Git and GitHub
10. Docker Compose for PostgreSQL

### Add after the MVP works

1.  Open-Meteo integration.
2.  Streamlit operations interface.
3.  Kafka or Redpanda.
4.  Apache Airflow.
5.  TimescaleDB.
6.  Cloud deployment and CI/CD.

**Final decision:** SupplyChainIQ will use a Python + PostgreSQL +
FastAPI + Power BI core. The first release will use a Python event
simulator and direct API ingestion rather than Kafka. This keeps the
project achievable while still demonstrating data engineering, backend
development, database design, machine learning and business
intelligence.

# SupplyChainIQ — Database & Schema Documentation (Phase 2)

**Status:** Phase 2 deliverable
**Database:** PostgreSQL 16 (Docker Compose service `db`)
**ORM:** SQLAlchemy 2.x · **Driver:** Psycopg 3 · **Migrations:** Alembic
**Models:** `app/db/models/entities.py` · **Migration:** `alembic/versions/4118a02ba944_initial_schema.py`

---

## 1. Design goals

- One CSV row in DataCo is an **order line item**, so `orders` and `order_items`
  are separate tables (parent / line).
- **An order is not assumed to be one shipment.** `orders 1—* shipments` is
  modelled even though Phase 3 ingestion will initially create one shipment per
  order from the historical data.
- Shipment **event history** (`shipment_events`) is append-only and separate from
  the derived **current state** (`shipments.current_status`).
- Event **occurrence time** (`event_time`) and **ingestion time**
  (`ingested_at`) are distinct columns.
- Duplicate events are prevented by a **unique `event_id`** idempotency key.
- **Provenance** (historical / simulated / external / predicted) is explicit via
  `data_origin` and `shipment_events.source_type`.
- `suppliers`, `warehouses`, `inventory_records` exist as **extensible empty
  scaffolds**; the DataCo dataset has no supplier/warehouse/inventory data, so
  no rows are fabricated into them.

---

## 2. Entity-relationship overview

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : "is ordered as"
    ORDERS ||--o{ SHIPMENTS : fulfilled_by
    SHIPMENTS ||--o{ SHIPMENT_EVENTS : has
    SHIPMENTS ||--o{ RISK_ASSESSMENTS : assessed_by
    SHIPMENTS ||--o{ ALERTS : triggers
    WAREHOUSES ||--o{ INVENTORY_RECORDS : stores
    PRODUCTS ||--o{ INVENTORY_RECORDS : measured_as
```

`suppliers` is standalone for now (no FK yet) — it will relate to future
supplementary supplier datasets and to `risk_assessments` via
`entity_type='supplier'`/`entity_id`.

---

## 3. Tables

All tables use `BIGINT` surrogate primary keys (`BIGSERIAL`) plus a
`(source_system, source_*_id)` unique source key for idempotent ingestion.
Timestamps are `TIMESTAMP WITH TIME ZONE`; `created_at`/`updated_at` default to
`now()`.

### 3.1 `customers`
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| source_system | VARCHAR(50) | default `dataco` |
| source_customer_id | BIGINT | unique with `source_system` |
| segment, city, state, country | VARCHAR | non-PII attributes only |
| created_at, updated_at | TIMESTAMPTZ | |

Constraint: `uq_customers_source (source_system, source_customer_id)`.
PII-like columns (name, email, password, street, zip) are intentionally omitted.

### 3.2 `products`
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| source_system | VARCHAR(50) | |
| source_product_id | BIGINT | DataCo `Product Card Id`; unique with `source_system` |
| name | VARCHAR(255) | |
| category_source_id | BIGINT | DataCo `Category Id` |
| category_name | VARCHAR(255) | |
| price | NUMERIC(12,2) | |
| image_url | VARCHAR(500) | |

Constraint: `uq_products_source`.

### 3.3 `orders`
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| source_system | VARCHAR(50) | |
| source_order_id | BIGINT | DataCo `Order Id`; unique with `source_system` |
| customer_id | BIGINT FK→customers.id | nullable |
| order_datetime | TIMESTAMPTZ | DataCo `order date (DateOrders)` |
| order_status | VARCHAR(40) | raw DataCo status |
| payment_type | VARCHAR(40) | DataCo `Type` |
| shipping_mode | VARCHAR(60) | |
| market, order_region, order_country, order_state, order_city | VARCHAR | geography |
| data_origin | enum `dataorigin_enum` | default `historical` |
| created_at, updated_at | TIMESTAMPTZ | |

Constraints: `uq_orders_source`, `fk_orders_customer_id_customers`.

### 3.4 `order_items`
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| order_id | BIGINT FK→orders.id | NOT NULL |
| product_id | BIGINT FK→products.id | nullable |
| source_system | VARCHAR(50) | |
| source_order_item_id | BIGINT | DataCo `Order Item Id`; unique with `source_system` |
| quantity | INTEGER | |
| unit_price, discount, item_total, sales | NUMERIC(12,2) | |
| discount_rate, profit_ratio | NUMERIC(8,4) | |
| created_at, updated_at | TIMESTAMPTZ | |

Constraints: `uq_order_items_source`, FKs to `orders` and `products`.

### 3.5 `shipments`
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| order_id | BIGINT FK→orders.id | NOT NULL — many shipments per order allowed |
| source_system | VARCHAR(50) | |
| source_shipment_key | VARCHAR(120) | unique with `source_system` (e.g. `dataco:<order_id>`) |
| shipping_mode | VARCHAR(60) | |
| scheduled_days | INTEGER | DataCo `Days for shipment (scheduled)` |
| actual_days | INTEGER | DataCo `Days for shipping (real)` (post-outcome) |
| shipped_at | TIMESTAMPTZ | DataCo `shipping date (DateOrders)` |
| expected_delivery_at | TIMESTAMPTZ | derived |
| actual_delivery_at | TIMESTAMPTZ | not in source; for real events later |
| delivery_status | VARCHAR(40) | raw DataCo `Delivery Status` |
| current_status | enum `shipmentstatus_enum` | **derived** state; default `unknown` |
| data_origin | enum `dataorigin_enum` | default `historical` |
| created_at, updated_at | TIMESTAMPTZ | |

Constraints: `uq_shipments_source`, `fk_shipments_order_id_orders`.
Indexes: `ix_shipments_order_id`, `ix_shipments_current_status`,
`ix_shipments_expected_delivery_at`.

### 3.6 `shipment_events` (append-only)
| Column | Type | Notes |
|---|---|---|
| id | BIGINT PK | |
| event_id | VARCHAR(120) UNIQUE NOT NULL | idempotency key from producer |
| shipment_id | BIGINT FK→shipments.id | NOT NULL |
| event_type | enum `eventtype_enum` | created, picked_up, in_transit, delay_reported, weather_risk, arrived_at_warehouse, delivered |
| event_time | TIMESTAMPTZ | when it **occurred** |
| ingested_at | TIMESTAMPTZ | when the system **received** it (default `now()`) |
| source_type | enum `eventsourcetype_enum` | historical, simulator, api, external, system |
| location_name | VARCHAR(255) | |
| latitude, longitude | NUMERIC(9,6) | |
| payload | JSONB | source-specific evidence |
| created_at | TIMESTAMPTZ | |

Constraints: `uq_shipment_events_event_id_` (duplicate prevention),
`fk_shipment_events_shipment_id_shipments`.
Index: `ix_shipment_events_shipment_time (shipment_id, event_time)`.

### 3.7 `suppliers` (scaffold, empty)
`id`, `source_system` (default `external`), `source_supplier_id` (nullable),
`name` (required), `country`, `region`, `created_at`, `updated_at`.
Constraint: `uq_suppliers_source`. **No DataCo rows may be loaded here.**

### 3.8 `warehouses` (scaffold, empty)
`id`, `source_system`, `source_warehouse_id`, `name`, `city`, `state`,
`country`, `latitude`, `longitude`, `created_at`, `updated_at`.
Constraint: `uq_warehouses_source`.

### 3.9 `inventory_records` (scaffold, empty)
`id`, `warehouse_id` FK, `product_id` FK, `quantity` (NOT NULL),
`snapshot_time`, `source_type` enum, `created_at`.
Index: `ix_inventory_warehouse_product_time`.

### 3.10 `risk_assessments`
`id`, `entity_type` enum (`shipment|supplier|warehouse|inventory`),
`entity_id` (generic), `shipment_id` FK (convenience), `method` enum
(`rule|prediction|composite`), `score` NUMERIC(6,3), `category`, `factors`
JSONB, `model_version`, `assessed_at`, `created_at`.
Indexes: `ix_risk_entity (entity_type, entity_id)`, `ix_risk_assessed_at`.

Keeping **observed facts**, **rule alerts**, **ML predictions** and **composite
scores** distinct is enforced by `method` + `data_origin`.

### 3.11 `alerts`
`id`, `alert_type`, `severity` enum (`low|medium|high|critical`), `entity_type`,
`entity_id`, `shipment_id` FK, `rule_id`, `dedup_key` (UNIQUE — prevents
duplicate active alerts), `status` enum (`open|acknowledged|resolved`),
`evidence` JSONB, `detected_at`, `acknowledged_at`, `resolved_at`,
`resolution_note`, `created_at`, `updated_at`.
Indexes: `ix_alerts_status`, `ix_alerts_severity`.

---

## 4. Provenance model

| Concept | Where | Values |
|---|---|---|
| Record origin | `orders.data_origin`, `shipments.data_origin`, `inventory_records.source_type` | historical, simulated, external, predicted |
| Event source | `shipment_events.source_type` | historical, simulator, api, external, system |
| Risk method | `risk_assessments.method` | rule, prediction, composite |

This lets the UI/API distinguish historical records from simulated events,
external API data and model predictions (required by the PRD/architecture).

---

## 5. Enumerations (stored as VARCHAR + CHECK)

`dataorigin_enum`, `shipmentstatus_enum`, `eventtype_enum`,
`eventsourcetype_enum`, `alertseverity_enum`, `alertstatus_enum`,
`riskmethod_enum`, `riskentitytype_enum`.

Stored `native_enum=False` with a `CHECK` constraint so new values can be added
through a normal migration without `ALTER TYPE` complexity.

---

## 6. Setup, migration and running

### Start PostgreSQL

```powershell
docker compose up -d db
docker compose ps
```

Host port is `POSTGRES_PORT` from `.env` (default `5433` in this project to
avoid clashing with a local PostgreSQL on 5432). `DATABASE_URL` must use the
same port.

### Apply migrations

```powershell
.\.venv\Scripts\Activate.ps1
python -m alembic upgrade head
python -m alembic current
```

`alembic/env.py` reads `DATABASE_URL` from application settings (or
`alembic -x db_url=... upgrade head` to override).

### Run the API

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- `GET /health` → `{"status":"ok","service":"SupplyChainIQ","environment":"development"}`
- `GET /health/db` → `{"status":"ok","database":"reachable"}` (200) or 503 when
  the database is unreachable.

---

## 7. Testing

- `tests/conftest.py` provisions an isolated `supplychainiq_test` database on
  the same server, drops/rebuilds its `public` schema, and applies
  `alembic upgrade head` once per session.
- Each test runs inside a transaction rolled back afterwards (via
  `join_transaction_mode="create_savepoint"`), so tests never persist data and
  never touch the development database.
- Run with:

```powershell
pytest
```

---

## 8. Assumptions and open decisions

1. **Shipment grain:** ingestion (Phase 3) will initially create one `shipments`
   row per `Order Id` with `source_shipment_key = "dataco:<Order Id>"`. The
   schema already allows multiple shipments per order.
2. **No delivered timestamp in source:** `expected_delivery_at`/`actual_delivery_at`
   are nullable; on-time/late is derived from scheduled vs actual days and
   `delivery_status`.
3. **Supplier / warehouse / inventory:** tables exist but stay empty until a
   supplementary dataset is approved; no synthetic rows are inserted here.
4. **Ingestion runs / data-quality tables** were added in Phase 3 (see below).
5. **Enum storage** is VARCHAR + CHECK for migration simplicity.
6. **`updated_at`** is maintained by SQLAlchemy `onupdate`; bulk SQL updates must
   set it explicitly.

---

## 9. Phase 3 additions (migration `66d3baf65143`)

Three tables were added without altering existing structures:

- **`ingestion_runs`** — source, file, status (`running/completed/failed`),
  start/finish times, rows read/inserted/skipped/failed, error summary, details
  JSONB. Indexes on `status` and `started_at`.
- **`data_quality_results`** — per-run checks (`required_columns_present`,
  `pii_columns_excluded`, `row_validation`, `rows_ingested`) with severity,
  pass/fail, affected count, details; FK → `ingestion_runs`.
- **`weather_observations`** — provider, location label, explicit lat/lon, kind
  (`current`/`forecast`), observation/forecast/retrieval times, temperature,
  precipitation, wind speed, weather code, `data_origin=external`, raw JSONB.

See [`ingestion.md`](./ingestion.md), [`api.md`](./api.md), [`events.md`](./events.md)
and [`weather.md`](./weather.md) for details.

---

## 10. Phase 4 additions (migration `398f9defa2da`)

Phase 4 reuses `risk_assessments` and `alerts` and adds one table plus lookup
indexes. It does **not** alter existing columns:

- **`monitoring_states`** (new) — per-rule condition state:
  `rule_id`, `entity_type`, `entity_id`, `is_triggered`, `first_triggered_at`,
  `last_evaluated_at`, `last_cleared_at`, timestamps;
  `UNIQUE(rule_id, entity_type, entity_id)` and an index on `is_triggered`.
  Used to create alerts only on a false→true condition transition.
- **Indexes added:** `ix_risk_assessments_shipment_assessed (shipment_id, assessed_at)`,
  `ix_alerts_shipment_status (shipment_id, status)`,
  `ix_alerts_rule_shipment (rule_id, shipment_id)`,
  `ix_alerts_detected_at (detected_at)`.
- **`risk_assessments.score` / `.category`** are already nullable; `insufficient_data`
  assessments store `score = NULL`, so no column change is required.

See [`monitoring.md`](./monitoring.md) and [`risk.md`](./risk.md) for details.

---

## 11. Phase 6 reporting views (migration `c6d1e2f3a4b5`)

Phase 6 adds six read-only views (no table or column changes):

- `vw_shipment_overview` — shipment/order attributes and derived flags
  (`is_valid_outcome`, `is_canceled`, `is_late`, `is_on_time`, `delay_days`,
  `data_origin`).
- `vw_delivery_performance` — monthly historical delivery counts, on-time/late
  rates and average delay.
- `vw_region_performance` — regional historical performance with sample counts.
- `vw_risk_assessment_latest` — latest rule-based risk assessment per shipment.
- `vw_active_alerts` — alerts with status open/acknowledged plus context.
- `vw_data_health` — ingestion runs with quality-check counts.

The dashboard API and Power BI both read these views so KPIs reconcile. See
[`reporting.md`](./reporting.md) and [`frontend.md`](./frontend.md).

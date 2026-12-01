# SupplyChainIQ — Historical Ingestion (Phase 3)

**Status:** Phase 3 deliverable
**Source:** DataCo SMART SUPPLY CHAIN (CC BY 4.0) — see `data_audit.md`
**Code:** `pipelines/ingestion/` (`schema.py`, `transform.py`, `dataco.py`, `run.py`)

---

## 1. Order / OrderItem / Shipment relationship (final decision)

- **`Order Id` → `orders.source_order_id`**: one row per order header.
- **`Order Item Id` → `order_items.source_order_item_id`**: the unique line item;
  many lines belong to one order.
- **One shipment per order for historical data**:
  `shipments.source_shipment_key = "dataco:<Order Id>"`. All order items of an
  order belong to its shipment **through `order_id`**.
- A dedicated order-item↔shipment join table was **not** added because the DataCo
  dataset provides shipment attributes (shipping date, scheduled/actual days,
  delivery status) only at order level — there is no line-level shipment
  granularity. The schema already allows `orders 1—* shipments` for future data.

No existing table structures were changed for this; Phase 3 adds three new
tables (`ingestion_runs`, `data_quality_results`, `weather_observations`) via
Alembic migration `66d3baf65143`.

---

## 2. Source & encoding

- Default path: `data/raw/DataCoSupplyChainDataset.csv` (original file, never modified).
- Encoding is auto-detected (UTF-8 sample probe, falling back to **Latin-1**);
  DataCo is Latin-1. The detected encoding is stored on the ingestion run.

## 3. Validation & cleaning (`transform.py`)

- Required columns must exist: `Order Id`, `Order Item Id`, `order date (DateOrders)`.
  Missing required columns abort the run with a recorded failure.
- Order date must parse; a row with an invalid/missing order date is counted as
  **failed** and not loaded. Other unparseable numbers become `NULL` rather than
  guessing values.
- Timestamps are normalised to **UTC** (naive source values are treated as UTC).
- `expected_delivery_at` is **derived** as `order_datetime + scheduled_days`
  (documented derived field).
- Historical `current_status` is derived from `Delivery Status`:
  `Late delivery / Shipping on time / Advance shipping → delivered`,
  `Shipping canceled → canceled`, otherwise `unknown`.

## 4. PII exclusion

`Customer Email`, `Customer Password`, `Customer Fname`, `Customer Lname`,
`Customer Street`, `Customer Zipcode`, `Order Zipcode` are **never read**
(excluded via `usecols`) and cannot be stored (models omit them). The run records
a `pii_columns_excluded` data-quality result listing any PII columns seen in the
source.

## 5. Idempotency

Every entity is upserted with PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` on
its unique source key:

| Entity | Conflict key |
|---|---|
| customers | `(source_system, source_customer_id)` |
| products | `(source_system, source_product_id)` |
| orders | `(source_system, source_order_id)` |
| order_items | `(source_system, source_order_item_id)` |
| shipments | `(source_system, source_shipment_key)` |

Inserted rows are counted with `RETURNING id` (rowcount is unreliable for
multi-row upserts). Re-running the pipeline inserts **0** new rows and counts
existing rows as skipped.

## 6. Batch processing

- The CSV is read in chunks (`pandas.read_csv(chunksize=batch_size)`); rows are
  not all held in memory.
- Large multi-row inserts are split so each statement stays below PostgreSQL's
  65,535-parameter limit (safe even for very large batch sizes).
- Per-entity ID maps are resolved with an `IN (...)` query per batch.

## 7. Ingestion tracking & data quality

`ingestion_runs` records: source, file, status (`running/completed/failed`),
start/finish time, rows read/inserted/skipped/failed, error summary, details JSON
(per-entity counts, failure samples, encoding).

`data_quality_results` records checks per run: `required_columns_present`,
`pii_columns_excluded`, `row_validation`, `rows_ingested`.

## 8. Actual ingestion results (verified)

Full run against the real dataset:

| Metric | Value |
|---|---|
| rows_read | 180,519 |
| rows_inserted (order items) | 180,519 |
| rows_failed | 0 |
| customers | 20,652 |
| products | 118 |
| orders | 65,752 |
| order_items | 180,519 |
| shipments | 65,752 |

Idempotent re-run (batch 10,000): `rows_inserted = 0`, `rows_skipped = 180,519`.

## 9. Commands

```powershell
docker compose up -d db
python -m alembic upgrade head
python -m pipelines.ingestion.run                     # full file
python -m pipelines.ingestion.run --limit 5000        # quick partial run
python -m pipelines.ingestion.run --batch-size 10000  # custom batch size
```

## 10. Failure behaviour

- Missing required columns → run recorded `failed`, `IngestionError` raised.
- A mid-run database error → transaction rolled back and a fresh `failed` run
  recorded, then `IngestionError` raised.
- Individual invalid rows are counted (`rows_failed`) and sampled in the run
  details; they never abort the whole run.

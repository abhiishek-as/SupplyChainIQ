# SupplyChainIQ — Reporting Views & KPI Definitions (Phase 6)

**Status:** Phase 6 deliverable
**Migration:** `alembic/versions/c6d1e2f3a4b5_phase6_reporting_views.py`
**Used by:** dashboard API (`/api/v1/dashboard/*`) and Power BI

All KPI calculations read these SQL views so the application, SQL and Power BI
share one definition. The dashboard backend does not re-implement formulas.

---

## 1. Reporting views

| View | Grain | Purpose |
|---|---|---|
| `vw_shipment_overview` | one row per shipment | Shipment + order attributes, validity/cancellation flags, `is_late`, `is_on_time`, `delay_days`, `data_origin`. Base for delivery KPIs. |
| `vw_delivery_performance` | one row per month | Historical observed deliveries by month with delivered/late/on-time counts, on-time and late rates, average delay for late deliveries. |
| `vw_region_performance` | one row per `order_region` | Historical observed deliveries, late count, on-time rate and average delay by region. |
| `vw_risk_assessment_latest` | one row per shipment (`DISTINCT ON`) | Latest **rule-based** (`method='rule'`) risk assessment with score, category, version, assessed_at and shipment/order context. |
| `vw_active_alerts` | one row per active alert | Alerts with status `open` or `acknowledged`, plus shipment/order context. |
| `vw_data_health` | one row per ingestion run | Run status, row counts, quality-check count and failed/error check counts. |

### `vw_shipment_overview` key flags

- `is_valid_outcome` — `delivery_status IN ('Late delivery','Shipping on time','Advance shipping')`.
- `is_canceled` — `delivery_status = 'Shipping canceled' OR order_status = 'CANCELED'`.
- `is_late` — `delivery_status = 'Late delivery'` (verified equal to `actual_days > scheduled_days`).
- `is_on_time` — `delivery_status IN ('Shipping on time','Advance shipping')` (delivered on or before schedule).
- `delay_days` — `GREATEST(actual_days − scheduled_days, 0)` for valid outcomes, else NULL.
- `data_origin` — `historical` / `simulated` / `external` / `predicted`.

## 2. KPI definitions (single source of truth)

| KPI | Definition / population |
|---|---|
| **Total shipments** | Count of all rows in `vw_shipment_overview`. |
| **Historical shipments** | Count where `data_origin = 'historical'`. |
| **Simulated shipments** | Count where `data_origin = 'simulated'`. |
| **Historical delivered** | Count where `data_origin = 'historical' AND is_valid_outcome`. Denominator for delivery rates. |
| **On-time delivery rate** | `count(is_on_time) / count(is_valid_outcome)` over historical shipments. On-time = `Shipping on time` or `Advance shipping`. |
| **Late rate** | `count(is_late) / count(is_valid_outcome)` over historical shipments. |
| **Late shipments** | `count(is_late)` over historical shipments. |
| **Canceled shipments** | `count(is_canceled)` over all shipments. |
| **Average delay (late)** | Mean `delay_days` for historical late deliveries (`avg(delay_days) FILTER (WHERE is_late)`). |
| **Active shipments** | `current_status NOT IN ('delivered','canceled')`. |
| **High-risk shipments** | Latest rule risk category in (`high`,`critical`) from `vw_risk_assessment_latest`. |
| **Open alerts** | Count of `vw_active_alerts` (`open` or `acknowledged`). |
| **Risk distribution** | Latest rule risk count grouped by `risk_category`. |
| **Delivery status distribution** | Historical shipments grouped by `delivery_status`. |
| **Alerts by severity** | Active alerts grouped by `severity`. |
| **Regional performance** | `vw_region_performance`, ordered by observed shipment count. |
| **Volume trend** | `vw_delivery_performance` monthly rows (latest 12 months). |

Rules:
- Historical delivery KPIs use **only** historical observed outcomes; simulated/operational shipments are excluded from rates.
- Missing values are never coerced to zero; a zero denominator yields `null` (rendered as `—`).
- The risk index is a heuristic 0–100 score, not a probability. Predicted delay is a model estimate, not an observed outcome.

## 3. Reconciliation

- `GET /api/v1/dashboard/overview` and `/data-health` are computed directly from
  these views, so API totals equal SQL totals by construction.
- Tests (`tests/integration/test_dashboard_api.py`) reconcile the API KPI totals
  against a direct `SELECT count(*) FROM vw_shipment_overview`.
- Power BI should connect to the views (not base tables) so report totals match
  the application.

## 4. Power BI connection

1. **Get Data → PostgreSQL database** (Npgsql provider).
2. Server `localhost:5433` (or the value of `POSTGRES_PORT`), database `supplychainiq`.
3. Use a read-only reporting role in production; for local development use the
   existing credentials from `.env` (never commit them).
4. Import the reporting views: `vw_shipment_overview`,
   `vw_delivery_performance`, `vw_region_performance`,
   `vw_risk_assessment_latest`, `vw_active_alerts`, `vw_data_health`.
5. Prefer **Import mode** for the local demo; document DirectQuery if used.
6. Report pages: Executive overview, Delivery performance, Regional performance,
   Risk & alerts. Supplier/inventory pages are omitted because the dataset has no
   such data.
7. Reconcile each measure against the SQL definition above before publishing.

## 5. Applying / updating views

```powershell
python -m alembic upgrade head     # applies migration c6d1e2f3a4b5
python -m alembic current          # should show c6d1e2f3a4b5 (head)
```

Downgrade drops the six views (no data loss):
```powershell
python -m alembic downgrade -1
```

## 6. Limitations

- No supplier, warehouse or inventory tables with data exist in the source, so
  supplier/inventory reporting is intentionally not built.
- The historical dataset is a 2015–2018 snapshot; there is no live feed.
- Weather observations are external context and are not joined to shipments
  without a defensible location mapping.

# SupplyChainIQ — Dataset Audit Report (Phase 1)

**Status:** Phase 1 deliverable
**Audit date:** 2026-12-01
**Dataset:** DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS
**Audited by:** `scripts/audit_dataset.py` (read-only)
**Companion documents:** [`data_dictionary.md`](./data_dictionary.md), [`phase_distribution.md`](./phase_distribution.md)

---

## 1. Summary

| Item | Value |
|---|---|
| Dataset | DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS (Version 3) |
| Primary file | `DataCoSupplyChainDataset.csv` |
| Rows | 180,519 |
| Columns | 53 |
| File size | 95,910,149 bytes (~91.5 MB) |
| Encoding | Latin-1 (ISO-8859-1) — **not** UTF-8 |
| Duplicate rows | 0 |
| Total missing cells | 336,209 |
| Date coverage | 2015-01-01 to 2018-02-06 |
| Fully unique column | `Order Item Id` (180,519 distinct values) |
| Record grain | One row = one order line item (not one order, not one shipment) |
| License | CC BY 4.0 (redistribution permitted with attribution) |

The dataset supports historical order/delivery analysis and a defensible
delivery-delay label. It does **not** contain supplier, warehouse or inventory
entities, so supplier-performance and inventory features cannot be built from
this dataset alone (see §11).

---

## 2. Dataset selection and rationale

DataCo Smart Supply Chain was prioritised because it:

- Is publicly and permanently published on Mendeley Data with a DOI.
- Carries an explicit **CC BY 4.0** license that permits redistribution with
  attribution (so a small sample fixture can be committed).
- Contains real order, shipping, delivery-status and scheduled-vs-actual
  timing fields needed for shipment monitoring and delay analysis.
- Has ~180k rows across 2015–2018 — enough volume for meaningful analysis and a
  baseline ML model.

Its main limitation is entity coverage: it is an **order-fulfilment** dataset,
not a multi-party logistics graph. There are no supplier IDs, warehouses,
inventory levels or carrier tracking events.

### 2.1 Provenance

| Field | Value |
|---|---|
| Title | DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS |
| Authors | Fabian Constante, Fernando Silva, António Pereira |
| Publisher | Mendeley Data |
| Version | 3 |
| Published | 12 March 2019 |
| DOI | 10.17632/8gx2fvg2k6.3 |
| License | CC BY 4.0 — https://creativecommons.org/licenses/by/4.0/ |
| Source page | https://data.mendeley.com/datasets/8gx2fvg2k6/3 |
| Retrieval date | 2026-12-01 |

### 2.2 Files and download URLs

| File | Size (bytes) | SHA-256 | Download URL |
|---|---|---|---|
| `DataCoSupplyChainDataset.csv` | 95,910,149 | `fa6d022ed437155e1a2f0378710602848703c8a7f203f7ff5d77805bf8480aa6` | https://data.mendeley.com/public-files/datasets/8gx2fvg2k6/files/72784be5-36d3-44fe-b75d-0edbf1999f65/file_downloaded |
| `DescriptionDataCoSupplyChain.csv` | 3,444 | `9828e34669bd6d77e3b4463364cc44a5d52446b5e246fc258758cfe592566c4b` | https://data.mendeley.com/public-files/datasets/8gx2fvg2k6/files/29dc7b05-dda6-4834-8354-5b5cc44430df/file_downloaded |

`tokenized_access_logs.csv` (95.4 MB clickstream) is part of the dataset but is
**not** used by SupplyChainIQ: it is web-session data, not supply-chain data.

Downloaded files live in `data/raw/` (git-ignored). The small, license-permitted
fixture `data/sample/DataCoSupplyChain_sample.csv` (150 rows × 46 columns, PII
columns dropped) is committed with attribution.

---

## 3. How this report was produced

```
.venv\Scripts\python.exe scripts\audit_dataset.py data\raw --json audit_report.json
```

The script is read-only and reports, per file: format/encoding, row and column
counts, per-column dtype, missing values, duplicates, unique-identifier
candidates, detected date columns with ranges, and status-column value sets.
The original dataset checksum is unchanged before and after the audit
(asserted by unit tests).

---

## 4. Files and formats

| File | Format | Encoding | Rows | Columns |
|---|---|---|---|---|
| `DataCoSupplyChainDataset.csv` | CSV (comma-delimited) | Latin-1 | 180,519 | 53 |
| `DescriptionDataCoSupplyChain.csv` | CSV (comma-delimited) | UTF-8 | 52 | 2 |

---

## 5. Columns and data types

Full per-column detail (official description, dtype, nulls, uniques and role) is
in [`data_dictionary.md`](./data_dictionary.md). Type breakdown of the 53
columns as read by pandas:

- **Integer (`int64`)** — 14 columns (IDs, days, quantities, binary flags).
- **Float (`float64`)** — 13 columns (money, ratios, coordinates, zip codes).
- **String (`str`)** — 26 columns (names, categories, dates-as-text, statuses).

Two date columns arrive as **text** (`order date (DateOrders)`,
`shipping date (DateOrders)`) and are detected and parsed by the audit.

---

## 6. Missing values

Only four columns contain nulls:

| Column | Missing count | Missing % |
|---|---|---|
| `Product Description` | 180,519 | 100.00% |
| `Order Zipcode` | 155,679 | 86.24% |
| `Customer Lname` | 8 | ~0.004% |
| `Customer Zipcode` | 3 | ~0.002% |

Notes:
- `Product Description` is entirely empty — it carries no information and must
  not be used.
- `Order Zipcode` is unusable for analysis (86% missing).
- The other 49 columns are fully populated.

---

## 7. Duplicate records

- **Exact duplicate rows: 0.**
- The dataset is line-item grain: `Order Item Id` is unique across all 180,519
  rows. `Order Id` repeats (65,752 distinct orders), so multiple rows share an
  order. De-duplication at ingestion must be done on `Order Item Id` (line) or
  deliberately aggregated to `Order Id` (order header) — not on whole rows.

---

## 8. Unique identifier candidates and key cardinality

| Column | Distinct values | Interpretation |
|---|---|---|
| `Order Item Id` | 180,519 | **Fully unique** — natural primary key per row |
| `Order Id` | 65,752 | Order header key (repeats per line) |
| `Customer Id` | 20,652 | Customer key |
| `Order Customer Id` | 20,652 | Same population as `Customer Id` |
| `Product Card Id` | 118 | Product key |
| `Order Item Cardprod Id` | 118 | Same population as `Product Card Id` |
| `Category Id` | 51 | Product category key |
| `Department Id` | 11 | Department key |

---

## 9. Date columns and ranges

| Column | Min | Max |
|---|---|---|
| `order date (DateOrders)` | 2015-01-01 00:00:00 | 2018-01-31 23:38:00 |
| `shipping date (DateOrders)` | 2015-01-03 00:00:00 | 2018-02-06 22:14:00 |

- 0 nulls in either date column.
- `(shipping date − order date)` is between 0.5 and 6.0 days (mean 3.50), with
  no negative intervals — a clean, trustworthy timing relationship.
- `shipping date` is described as the "exact date and time of shipment", **not**
  a delivery date. There is no explicit delivered-on timestamp in the data.

---

## 10. Status / categorical value sets

**`Delivery Status`** (4 values, 0 nulls):

| Value | Count |
|---|---|
| Late delivery | 98,977 |
| Advance shipping | 41,592 |
| Shipping on time | 32,196 |
| Shipping canceled | 7,754 |

**`Order Status`** (9 values, 0 nulls):
`COMPLETE` (59,491), `PENDING_PAYMENT` (39,832), `PROCESSING` (21,902),
`PENDING` (20,227), `CLOSED` (19,616), `ON_HOLD` (9,804), `SUSPECTED_FRAUD`
(4,062), `CANCELED` (3,692), `PAYMENT_REVIEW` (1,893).

**`Product Status`** (1 value): `0` for all 180,519 rows — constant, no signal.

Other useful categories: `Shipping Mode` (Standard Class 107,752; Second Class
35,216; First Class 27,814; Same Day 9,737), `Market` (5 values), `Customer
Segment` (Consumer/Corporate/Home Office), `Type` (DEBIT/TRANSFER/PAYMENT/CASH).

---

## 11. ML target and leakage analysis

**The label is defensible but two columns leak it.**

- `Late_delivery_risk` (0/1) is **exactly** `Delivery Status == "Late delivery"`:
  both equal 98,977, and a crosstab shows a perfect one-to-one mapping
  (`Late delivery` ⇔ `1`; every other status ⇔ `0`). It is a **derived,
  post-outcome label** and must never be used as a feature.
- `Days for shipping (real)` is the **actual** transit duration — only known
  after shipment completes. It is also post-outcome.
- `Delivery Status` itself is the outcome.

**Recommended target for Phase 5:** `is_late = (Days for shipping (real) >
Days for shipment (scheduled))` or equivalently `Delivery Status == "Late
delivery"` (they coincide). Class balance: **54.8% late / 45.2% not late** —
mildly imbalanced, so precision/recall/F1/ROC-AUC must be reported, not accuracy
alone.

**Leakage-prone columns to exclude from features:** `Late_delivery_risk`,
`Delivery Status`, `Days for shipping (real)`, `shipping date (DateOrders)`.
Features must be restricted to what is known at order/shipment time (scheduled
days, mode, category, geography, quantities, prices, order date parts).

**Prediction-time caveat:** the dataset has no live event stream. Phase 5 must
define the prediction point explicitly (e.g. at order placement) and split
train/test by `order date` to avoid future leakage.

---

## 12. Data-quality and privacy notes

- **Encoding:** Latin-1, not UTF-8. Readers must set the correct encoding or the
  load fails (this was hit and handled in the audit).
- **Description coverage:** the official description file documents 52 fields;
  `Order Zipcode` and `shipping date (DateOrders)` have no official description.
- **Constant columns:** `Product Status` (always 0) carries no information.
- **Empty column:** `Product Description` is 100% null.
- **PII-like columns present:** `Customer Email`, `Customer Password`
  (described as a "masked customer key"), `Customer Fname`, `Customer Lname`,
  `Customer Street`, `Customer Zipcode`, `Order Zipcode`. These must be
  excluded from ingested analytical tables, API responses and any UI. The
  committed sample fixture drops them.
- **No explicit delivery timestamp:** "on-time vs late" must be derived from
  scheduled vs real shipping days plus `Delivery Status`.

---

## 13. Dataset coverage vs proposed SupplyChainIQ features

Because the dataset is order-fulfilment data, some planned features are not
supported. Honest scoping now prevents fabricated metrics later.

### Supported by this dataset

| Feature (PRD ref) | Basis in the data |
|---|---|
| Historical data ingestion & validation (FR-01) | Full CSV with stable keys |
| Order/shipment record model (FR-02, partial) | `Order Id`, `Order Item Id`, dates, statuses, geography |
| Delivery-status monitoring (FR-04) | `Delivery Status`, `Order Status` |
| Delayed-shipment detection (FR-05) | `Delivery Status = Late`, real vs scheduled days |
| On-time / late / average-delay metrics (FR-06 metrics, shipment-level) | real vs scheduled days, `Delivery Status` |
| Cancellation rate | `Order Status = CANCELED`, `Delivery Status = Shipping canceled` |
| Delivery-delay prediction (FR-07) | Defensible label; rich pre-outcome features (§11) |
| Geographic reporting | `Order Country/Region/State/City`, `Market`, `Latitude/Longitude` |
| Power BI reporting views (FR-11) | Shipment/delivery KPIs supported |
| Simulated shipment-event stream (FR-03) | Independently generated by the event simulator (not from this data) |

### Not supported by this dataset

| Feature | Reason |
|---|---|
| **Supplier performance/risk (FR-06)** | **No supplier ID or name column exists.** Cannot attribute orders to suppliers. |
| **Warehouse management** | No warehouse entity or warehouse inventory. |
| **Inventory snapshots / stock-out risk (FR-09)** | No stock levels, reorder points or demand fields. |
| **Route/segment model** | Only customer/store location fields; no routes or carrier legs. |
| **True shipment event history (FR-03 from real data)** | Dataset has order/shipping timestamps, not a lifecycle event stream. Events must be simulated and labelled as such. |
| **Weather correlation** | Possible only as P1 using geographic fields + an external API; no weather fields in dataset. |

### Deferred

- Weather integration (P1; needs Open-Meteo + defensible location/time mapping).
- Supplier analytics (would require a different or supplementary dataset).
- Inventory exposure (would require a different or supplementary dataset).
- Live carrier/GPS tracking (explicitly out of scope; events are simulated).

---

## 14. Limitations

- Historical snapshot only (2015–2018); not representative of current operations.
- Single-company synthetic/anonymised fulfilment data; ML performance will not
  generalise to other businesses.
- No supplier, warehouse, inventory or true event-timeline data.
- "Delivery" timing is inferred from scheduled vs real shipping days, not an
  explicit delivered timestamp.

---

## 15. Reproducibility

```powershell
# Activate the environment
.\.venv\Scripts\Activate.ps1

# Audit the raw dataset (prints a summary, optional JSON report)
python scripts\audit_dataset.py data\raw --json audit_report.json

# Regenerate the committed sample fixture from the raw file
python scripts\make_sample_fixture.py
```

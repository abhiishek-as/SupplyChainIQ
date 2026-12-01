# SupplyChainIQ — Data Dictionary

**Dataset:** DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS (Version 3)
**Source file:** `DataCoSupplyChainDataset.csv` — 180,519 rows × 53 columns
**License:** CC BY 4.0 (see [`data_audit.md`](./data_audit.md) §2 for provenance)
**Generated from:** actual data plus the official `DescriptionDataCoSupplyChain.csv`

---

## 1. How to read this dictionary

- **pandas dtype** — the type pandas infers when the file is read (Latin-1).
- **Logical type** — the intended semantic type after ingestion.
- **Missing** — count of null cells in the real dataset.
- **Unique** — count of distinct non-null values.
- **Role** — intended use in SupplyChainIQ:
  - `identifier` — key / foreign key
  - `date` — parsed timestamp
  - `status` — categorical status / label
  - `measure` — numeric metric or amount
  - `category` — categorical attribute
  - `leakage` — post-outcome field; must not be used as an ML feature
  - `pii` — sensitive-looking; exclude from ingested tables/APIs/UI
  - `constant` — no variation; not useful

Two columns (`Order Zipcode`, `shipping date (DateOrders)`) have no official
description in the source file; their meaning is inferred and marked.

---

## 2. Column dictionary

| # | Column | pandas dtype | Logical type | Missing | Unique | Role | Official description |
|---:|---|---|---|---:|---:|---|---|
| 1 | Type | str | category | 0 | 4 | category | Type of transaction made |
| 2 | Days for shipping (real) | int64 | integer | 0 | 7 | leakage | Actual shipping days of the purchased product (post-outcome) |
| 3 | Days for shipment (scheduled) | int64 | integer | 0 | 4 | measure | Days of scheduled delivery of the purchased product |
| 4 | Benefit per order | float64 | float | 0 | 21,998 | measure | Earnings per order placed |
| 5 | Sales per customer | float64 | float | 0 | 2,927 | measure | Total sales per customer made per customer |
| 6 | Delivery Status | str | status | 0 | 4 | status / leakage | Delivery status: Advance shipping, Late delivery, Shipping canceled, Shipping on time |
| 7 | Late_delivery_risk | int64 | integer (0/1) | 0 | 2 | leakage | 1 if late, 0 if not late. **Exactly equals `Delivery Status = Late delivery`.** |
| 8 | Category Id | int64 | integer | 0 | 51 | identifier | Product category code |
| 9 | Category Name | str | category | 0 | 50 | category | Description of the product category |
| 10 | Customer City | str | category | 0 | 563 | category | City where the customer made the purchase |
| 11 | Customer Country | str | category | 0 | 2 | category | Country where the customer made the purchase |
| 12 | Customer Email | str | string | 0 | 1 | pii | Customer's email (constant placeholder) |
| 13 | Customer Fname | str | string | 0 | 782 | pii | Customer first name |
| 14 | Customer Id | int64 | integer | 0 | 20,652 | identifier | Customer ID |
| 15 | Customer Lname | str | string | 8 | 1,109 | pii | Customer last name |
| 16 | Customer Password | str | string | 0 | 1 | pii | Masked customer key (constant placeholder) |
| 17 | Customer Segment | str | category | 0 | 3 | category | Consumer, Corporate, Home Office |
| 18 | Customer State | str | category | 0 | 46 | category | State of the store where the purchase is registered |
| 19 | Customer Street | str | string | 0 | 7,458 | pii | Street of the store where the purchase is registered |
| 20 | Customer Zipcode | float64 | float/string | 3 | 995 | pii | Customer zip code |
| 21 | Department Id | int64 | integer | 0 | 11 | identifier | Department code of store |
| 22 | Department Name | str | category | 0 | 11 | category | Department name of store |
| 23 | Latitude | float64 | float | 0 | 11,250 | measure | Latitude of store location |
| 24 | Longitude | float64 | float | 0 | 4,487 | measure | Longitude of store location |
| 25 | Market | str | category | 0 | 5 | category | Africa, Europe, LATAM, Pacific Asia, USCA |
| 26 | Order City | str | category | 0 | 3,597 | category | Destination city of the order |
| 27 | Order Country | str | category | 0 | 164 | category | Destination country of the order |
| 28 | Order Customer Id | int64 | integer | 0 | 20,652 | identifier | Customer order code (same population as `Customer Id`) |
| 29 | order date (DateOrders) | str | datetime | 0 | 65,752 | date | Date on which the order is made |
| 30 | Order Id | int64 | integer | 0 | 65,752 | identifier | Order code (repeats per line item) |
| 31 | Order Item Cardprod Id | int64 | integer | 0 | 118 | identifier | Product code from RFID reader (same population as `Product Card Id`) |
| 32 | Order Item Discount | float64 | float | 0 | 1,017 | measure | Order item discount value |
| 33 | Order Item Discount Rate | float64 | float | 0 | 18 | measure | Order item discount percentage |
| 34 | Order Item Id | int64 | integer | 0 | 180,519 | identifier | Order item code — **fully unique (row primary key)** |
| 35 | Order Item Product Price | float64 | float | 0 | 75 | measure | Price of product without discount |
| 36 | Order Item Profit Ratio | float64 | float | 0 | 162 | measure | Order item profit ratio |
| 37 | Order Item Quantity | int64 | integer | 0 | 5 | measure | Number of products per order |
| 38 | Sales | float64 | float | 0 | 193 | measure | Value in sales |
| 39 | Order Item Total | float64 | float | 0 | 2,927 | measure | Total amount per order |
| 40 | Order Profit Per Order | float64 | float | 0 | 21,998 | measure | Order profit per order |
| 41 | Order Region | str | category | 0 | 23 | category | Region of the world where the order is delivered |
| 42 | Order State | str | category | 0 | 1,089 | category | State of the region where the order is delivered |
| 43 | Order Status | str | status | 0 | 9 | status | COMPLETE, PENDING, CLOSED, PENDING_PAYMENT, CANCELED, PROCESSING, SUSPECTED_FRAUD, ON_HOLD, PAYMENT_REVIEW |
| 44 | Order Zipcode | float64 | float/string | 155,679 | 609 | pii | Not described in official file; order destination zip (86% missing — unusable) |
| 45 | Product Card Id | int64 | integer | 0 | 118 | identifier | Product code |
| 46 | Product Category Id | int64 | integer | 0 | 51 | identifier | Product category code |
| 47 | Product Description | float64 | string | 180,519 | 0 | constant | Product description (100% empty — unusable) |
| 48 | Product Image | str | string | 0 | 118 | category | Link to visit/purchase the product |
| 49 | Product Name | str | category | 0 | 118 | category | Product name |
| 50 | Product Price | float64 | float | 0 | 75 | measure | Product price |
| 51 | Product Status | int64 | integer | 0 | 1 | constant | Product stock status (always 0 — no variation) |
| 52 | shipping date (DateOrders) | str | datetime | 0 | 63,701 | date | Not described in official file; "exact date and time of shipment" (not delivery) |
| 53 | Shipping Mode | str | category | 0 | 4 | category | Standard Class, First Class, Second Class, Same Day |

---

## 3. Value sets for key categorical columns

| Column | Values |
|---|---|
| `Delivery Status` | Late delivery (98,977); Advance shipping (41,592); Shipping on time (32,196); Shipping canceled (7,754) |
| `Order Status` | COMPLETE (59,491); PENDING_PAYMENT (39,832); PROCESSING (21,902); PENDING (20,227); CLOSED (19,616); ON_HOLD (9,804); SUSPECTED_FRAUD (4,062); CANCELED (3,692); PAYMENT_REVIEW (1,893) |
| `Shipping Mode` | Standard Class (107,752); Second Class (35,216); First Class (27,814); Same Day (9,737) |
| `Market` | LATAM (51,594); Europe (50,252); Pacific Asia (41,260); USCA (25,799); Africa (11,614) |
| `Customer Segment` | Consumer (93,504); Corporate (54,789); Home Office (32,226) |
| `Type` | DEBIT (69,295); TRANSFER (49,883); PAYMENT (41,725); CASH (19,616) |
| `Product Status` | 0 (180,519) — constant |

---

## 4. Derived fields proposed for later phases

These are **not** in the source and must be clearly marked as derived when used:

| Derived field | Definition from source |
|---|---|
| `actual_transit_days` | `shipping date` − `order date`, in days (0.5–6.0; no negatives) |
| `is_late` | `Days for shipping (real)` > `Days for shipment (scheduled)`, or `Delivery Status = "Late delivery"` (equivalent) |
| `delay_days` | `max(0, Days for shipping (real)` − `Days for shipment (scheduled))` |
| `order_year` / `order_month` / `order_weekday` | Parts of `order date (DateOrders)` |
| `is_canceled` | `Order Status = "CANCELED"` or `Delivery Status = "Shipping canceled"` |

`Late_delivery_risk` is **not** a derived field to keep — it is a pre-existing
label that duplicates `Delivery Status`; it should be treated as target-only and
excluded from features.

---

## 5. Excluded from ingestion

Do not load into analytical tables, APIs or UI:

- PII-like: `Customer Email`, `Customer Password`, `Customer Fname`,
  `Customer Lname`, `Customer Street`, `Customer Zipcode`, `Order Zipcode`.
- Unusable: `Product Description` (100% null), `Product Status` (constant).
- Target-only: `Late_delivery_risk` (and `Delivery Status` / `Days for shipping
  (real)` as features).

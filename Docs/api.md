# SupplyChainIQ — Shipment & Order APIs (Phase 3)

**Status:** Phase 3 deliverable
**Base path:** `/api/v1` · **Framework:** FastAPI · **Docs:** `/docs` (OpenAPI)

All list endpoints are paginated (`limit` ≤ 200, default 50; `offset` ≥ 0) and
return a `{items, total, limit, offset}` envelope. Responses never include
customer PII.

---

## 1. Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/shipments` | List/filter/paginate shipments |
| GET | `/api/v1/shipments/{shipment_id}` | Shipment detail (by DB id) |
| GET | `/api/v1/shipments/{shipment_id}/events` | Event history (oldest first) |
| GET | `/api/v1/orders/{order_id}` | Order detail (by DB id) with items + shipment ids |
| POST | `/api/v1/events` | Ingest a shipment event (see `events.md`) |

`{shipment_id}` / `{order_id}` are internal DB primary keys. The DataCo
`source_order_id` is included in every response for traceability.

## 2. Shipment list filters

| Query | Meaning |
|---|---|
| `status` | Derived current status (`delivered`, `in_transit`, `canceled`, …) |
| `risk` | `late` \| `on_time` \| `ahead` \| `canceled` (maps to DataCo Delivery Status) |
| `delivery_status` | Raw Delivery Status string |
| `order_id` | Internal order id |
| `source_order_id` | DataCo `Order Id` |

Invalid values (e.g. `limit=0`, `limit=500`, `offset=-1`, unknown enum) return
`422`. Unknown shipment/order ids return `404` with `{"detail": "..."}`.

## 3. Example responses (real data)

`GET /api/v1/shipments?limit=2` → `200`
```json
{
  "items": [
    {
      "id": 1, "order_id": 1, "source_order_id": 77202,
      "shipping_mode": "Standard Class",
      "current_status": "delivered", "delivery_status": "Advance shipping",
      "shipped_at": "2018-02-03T22:56:00Z",
      "expected_delivery_at": "2018-02-04T22:56:00Z",
      "data_origin": "historical"
    }
  ],
  "total": 65752, "limit": 2, "offset": 0
}
```

`GET /api/v1/shipments/1` → `200`
```json
{
  "id": 1, "order_id": 1, "source_order_id": 77202,
  "shipping_mode": "Standard Class",
  "current_status": "delivered", "delivery_status": "Advance shipping",
  "shipped_at": "2018-02-03T22:56:00Z",
  "expected_delivery_at": "2018-02-04T22:56:00Z",
  "scheduled_days": 4, "actual_days": 3, "actual_delivery_at": null,
  "created_at": "...", "updated_at": "...", "data_origin": "historical",
  "order": {
    "order_id": 1, "source_order_id": 77202, "order_status": "COMPLETE",
    "market": "Pacific Asia", "order_country": "Indonesia",
    "order_region": "Southeast Asia"
  }
}
```

`GET /api/v1/shipments/1/events` → `200`
```json
{
  "items": [
    {
      "id": 1, "event_id": "sim-1-created", "event_type": "created",
      "event_time": "2018-02-01T22:56:00Z",
      "ingested_at": "2026-12-01T06:44:20.101027Z",
      "source_type": "simulator",
      "location_name": null, "latitude": null, "longitude": null
    }
  ],
  "total": 6, "limit": 50, "offset": 0
}
```

`GET /api/v1/orders/1` → `200`
```json
{
  "id": 1, "source_order_id": 77202, "order_datetime": "2018-01-31T22:56:00Z",
  "order_status": "COMPLETE", "payment_type": "DEBIT",
  "shipping_mode": "Standard Class", "market": "Pacific Asia",
  "order_country": "Indonesia", "order_region": "Southeast Asia",
  "data_origin": "historical",
  "items": [ { "id": 1, "source_order_item_id": 180517, "quantity": 1, "...": "..." } ],
  "shipment_ids": [1]
}
```

## 4. PII

Shipment and order schemas expose only operational/order attributes. Customer
identity fields (email, password, name, street, zip) are neither stored nor
returned; tests assert their absence from API responses.

## 5. Run

```powershell
docker compose up -d db
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# http://127.0.0.1:8000/docs
```

## 6. Phase 6 dashboard & reporting additions

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/dashboard/overview` | KPI totals, monthly trend, delivery/risk distributions, alerts by severity, regions, recent high-risk shipments (computed from SQL reporting views). |
| GET | `/api/v1/dashboard/data-health` | Ingestion runs, quality checks, provenance counts, events/weather/risk counts, model availability and freshness. |

The shipment register also supports search and sorting:

- `q` — search shipment id, source order id, delivery status, current status, country or region.
- `sort` — one of `id`, `expected_delivery_at`, `shipped_at`, `current_status`, `delivery_status`, `source_order_id`, `order_datetime`.
- `order` — `asc` or `desc`.

`GET /api/v1/shipments` response items now include `order_country` and `order_region` for the register view. The control-tower UI is served at `/dashboard/`. See [`frontend.md`](./frontend.md) and [`reporting.md`](./reporting.md).

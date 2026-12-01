# SupplyChainIQ — Shipment Events & Simulator (Phase 3)

**Status:** Phase 3 deliverable
**Code:** `app/services/events.py`, `event_simulator/run.py`, route `app/api/routes/events.py`
**Table:** `shipment_events` (append-only)

---

## 1. Event processing rules

1. The event history is **append-only**; existing events are never modified.
2. Each event has a unique `event_id`. Duplicate `event_id` submissions are
   **safely ignored** (`created = false`), giving idempotent ingestion.
3. `event_time` (when it occurred) is stored separately from `ingested_at`
   (when the system received it; server default `now()`).
4. **Current status derivation** from the full accepted event history:
   - If any `delivered` event exists → `delivered` (terminal, never regresses).
   - Otherwise the event with the latest `event_time` determines the status.
   - Late-arriving older events therefore do **not** regress the status.
5. Events for shipments that do not exist are rejected.

Event → status mapping: `created`, `picked_up`, `in_transit`, `delay_reported`,
`weather_risk`, `out_for_delivery`, `arrived_at_warehouse`, `delivered`.

## 2. Event source types

`historical | simulator | api | external | system`. Generated events always use
`source_type = "simulator"`. Simulated events are **not** real carrier/GPS
tracking and carry `payload = {"simulated": true, ...}`.

## 3. Ingestion endpoint

`POST /api/v1/events`
```json
{
  "shipment_id": 1,
  "event_id": "api-evt-1",
  "event_type": "in_transit",
  "event_time": "2026-01-05T10:00:00Z",
  "source_type": "simulator",
  "location_name": null,
  "latitude": null,
  "longitude": null,
  "payload": {}
}
```
Response (`200`):
```json
{"event_id": "api-evt-1", "shipment_id": 1, "created": true, "current_status": "in_transit"}
```
Re-posting the same `event_id` returns `created: false`. Nonexistent shipment →
`404`; invalid body → `422`.

## 4. Simulator

`event_simulator/run.py` selects existing shipments and generates a deterministic
lifecycle: `created → picked_up → in_transit → [delay_reported] → out_for_delivery
→ delivered`. Event IDs are deterministic (`sim-<shipment_id>-<event_type>`) so
re-running does not duplicate events.

```powershell
python -m event_simulator.run --limit 5 --seed 42
python -m event_simulator.run --shipment-id 1
```

Verified run: 5 shipments → 27 events (created/picked_up/in_transit/
out_for_delivery/delivered ×5, delay_reported ×2), all `source_type=simulator`,
derived status `delivered`; a second run created 0 (27 duplicates skipped).

The simulator never fabricates GPS coordinates (location is left null) and never
targets a nonexistent shipment.

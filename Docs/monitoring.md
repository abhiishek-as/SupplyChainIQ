# SupplyChainIQ — Shipment Monitoring & Alerts (Phase 4)

**Status:** Phase 4 deliverable
**Code:** `app/services/monitoring.py`, `app/services/alerts.py`, `scripts/run_monitoring.py`, `scripts/seed_simulated_shipments.py`
**CLI:** `python scripts/run_monitoring.py`

---

## 1. Operational scope (historical vs simulated safety)

- **Operational shipment** = `current_status NOT IN {delivered, canceled}` **and**
  `data_origin != historical`.
- Historical DataCo records (expected delivery 2015–2018) are closed historical
  facts used for analytics. They are **never** treated as operational, even if a
  stray event made them non-terminal. This prevents false overdue alerts without
  modifying dates or re-labelling records.
- Monitoring demos use **labelled simulated fixtures** created by
  `scripts/seed_simulated_shipments.py` (`data_origin=simulated`,
  `source_system=simulator`, valid expected-delivery schedules relative to
  `--as-of`, simulated events). Re-running the seeder is idempotent and never
  touches historical rows.
- The Phase 3 event simulator is unchanged.

## 2. Rules (all time thresholds in HOURS)

| Rule ID | Trigger | Severity |
|---|---|---|
| `OVERDUE_SHIPMENT` | operational + `expected_delivery_at` + `hours_overdue > grace`, all in hours | `MEDIUM` then `HIGH` at `high_hours` (48), `CRITICAL` at `critical_hours` (120) |
| `SHIPMENT_INACTIVITY` | operational + ≥1 event + `hours_since_last_event > inactivity_hours` (24) | `MEDIUM`, `HIGH` at `high_multiplier × threshold` |
| `DELAY_REPORTED` | operational + `current_status == delay_reported` | `HIGH` |

`expected_delivery_at` NULL → overdue rule skipped (recorded `insufficient_data`).
No events → inactivity rule skipped. Terminal/historical → never evaluated.

Configuration (`.env`) — all hours, validated `grace < high < critical`:
```
MONITORING_OVERDUE_GRACE_HOURS=0
MONITORING_OVERDUE_HIGH_HOURS=48
MONITORING_OVERDUE_CRITICAL_HOURS=120
MONITORING_INACTIVITY_HOURS=24
MONITORING_INACTIVITY_HIGH_MULTIPLIER=2
```

## 3. Recurrence, de-duplication and lifecycle

- Each `(rule_id, shipment)` condition state is tracked in `monitoring_states`.
- An alert is created **only on a false→true transition** — i.e. after the
  condition clears and reoccurs.
- If an alert is **resolved while the condition persists**, monitoring does **not**
  recreate it (state stays triggered).
- When a condition **clears** (or the shipment becomes terminal/non-operational),
  the state is cleared and any active alert for that rule+shipment is
  **auto-resolved** (`resolution_note` records the reason). Alert history is kept.
- `alerts.dedup_key` is unique: `"{rule_id}:shipment:{id}:episode:{n}"`, where
  `n` increments per new episode only.
- Lifecycle via API: `OPEN → ACKNOWLEDGED → RESOLVED` (no dismiss); invalid
  transitions return `409`; resolving requires a note.

## 4. Provenance

Alert `evidence` includes the rule inputs plus `data_origin` and
`"simulated": true` when derived from simulated data / simulator events. Simulated
alerts are never presented as live/GPS tracking.

## 5. Running

```powershell
# 1) Create labelled simulated fixtures (valid schedules; no history touched)
python scripts/seed_simulated_shipments.py --scenario overdue --count 2 --prefix demo
python scripts/seed_simulated_shipments.py --scenario inactive --count 1 --prefix demo-inactive
python scripts/seed_simulated_shipments.py --scenario delay    --count 1 --prefix demo-delay

# 2) Evaluate operational shipments (alerts + risk index)
python scripts/run_monitoring.py
python scripts/run_monitoring.py --now 2026-12-01T12:00:00Z
python scripts/run_monitoring.py --dry-run
```

Scenarios: `on_time`, `due_soon`, `overdue`, `overdue_critical`, `inactive`,
`delay`.

## 6. Tests

`tests/unit/test_monitoring_rules.py`, `test_alert_recurrence.py`,
`test_alert_lifecycle.py`; `tests/integration/test_monitoring.py`,
`test_seed_simulated_shipments.py`, `test_alerts_api.py`. Existing Phases 1–3
tests remain green. Run `pytest`.

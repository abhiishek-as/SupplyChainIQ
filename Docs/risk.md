# SupplyChainIQ — Heuristic Risk Index (Phase 4)

**Status:** Phase 4 deliverable
**Code:** `app/services/risk.py` · **Version:** `rules-v1`
**API:** `GET /api/v1/risks/latest`, `GET /api/v1/shipments/{id}/risk`

---

## 1. What it is (and is not)

- A deterministic **heuristic risk index from 0 to 100**. It is **not a
  probability, confidence, or calibrated score** — the API response is labelled
  `heuristic_risk_index`.
- Computed only for **operational shipments** (non-terminal, non-historical). It
  never scores closed historical records.
- `risk_assessments.method = rule`; `model_version = "rules-v1"`. Each monitoring
  run appends one assessment row (append-only audit).

## 2. Inputs

**Allowed (known before delivery):** `expected_delivery_at`, `current_status`,
`scheduled_days`, `shipping_mode`, order value (Σ `order_items.item_total`),
event metadata (`ingested_at`/types), and `now`.

**Forbidden (never read):** `delivery_status` (outcome), `actual_days`,
`actual_delivery_at`, and the DataCo `Late_delivery_risk` field. A unit test
enforces this with a guard object.

## 3. Factors, rationale and class

**Operational signals** (time/event-driven):
| Factor | Range | Why included | Rule |
|---|---|---|---|
| `overdue_pressure` | 0–35 | Overdue is the strongest operational exception. | `hours_overdue > 0`: `min(35, 10 + 5·ceil(hours_overdue/24))`; due within 24h: `5`; else `0`. NULL expected → 0 (`insufficient_data`). |
| `delay_signal` | 0–25 | Explicit delay event is direct evidence. | `25` if `current_status == delay_reported`. |
| `inactivity` | 0–15 | Stalled progress is an operational red flag. | `15` beyond threshold; `7` at ≥0.5×threshold; else `0`. No events → 0 (`insufficient_data`). |

**Exposure/context factors** (static order attributes that modulate impact):
| Factor | Range | Why included | Rule |
|---|---|---|---|
| `schedule_exposure` | 0–10 | Longer committed transit has more variance. | `scheduled_days`: ≥4→10, ≥2→6, ≥1→3, else 0. |
| `mode_exposure` | 0–10 | Faster service levels have less buffer. | Same Day 10, First Class 8, Second Class 5, Standard 3, unknown 3. |
| `value_exposure` | 0–5 | Higher-value shipments carry more business impact. | order value ≥1000→5, ≥500→3, else 0. |

Maximum total = 35+25+15+10+10+5 = **100**. Bands: `low <25`, `medium 25–49`,
`high 50–74`, `critical ≥75`.

## 4. Missing data is never "low risk"

- Missing core input `expected_delivery_at` → `assessed = false`,
  **`score = NULL`**, `category = "insufficient_data"` — never `low`.
- Optional gaps report `insufficient_data: true` per factor, a
  `data_completeness` coverage ratio, and `missing_inputs`.
- `risk_assessments.score` and `.category` are nullable (verified in model,
  migration, and DB), so storing a NULL score needs no schema change and does
  not affect Phases 1–3 (which never write this table).

## 5. Weather

Weather is **not** applied: the dataset has no shipment GPS (store coordinates
are not shipment locations). `weather_context` reports
`available: false`, reason `no_defensible_location_mapping`. Weather is
contextual only and never a risk proof.

## 6. API response (shape)

```json
{
  "shipment_id": 242009,
  "score": 42.0,
  "category": "medium",
  "method": "rule",
  "model_version": "rules-v1",
  "label": "heuristic_risk_index",
  "assessed": true,
  "data_completeness": 1.0,
  "missing_inputs": [],
  "factors": { "overdue_pressure": {"points": 5.0, "class": "operational", "...": "..."} }
}
```
`insufficient_data` rows return `score: null` and `assessed: false`; `min_score`
filters exclude NULL scores.

## 7. Limitations

Heuristic weights are documented and versioned, not calibrated. They indicate
relative operational concern, not a guaranteed outcome; a public dataset model is
out of scope (Phase 5).

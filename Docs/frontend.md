# SupplyChainIQ — Control Tower Frontend (Phase 6)

**Status:** Phase 6 deliverable
**Location:** `dashboards/web/` — served by FastAPI at `/dashboard/`
**Files:** `index.html`, `styles.css`, `app.js`
**Visual reference:** `Docs/design-reference.png`

---

## 1. Visual identity

The control tower reproduces the approved reference identity:

- **Deep midnight navy / dark blue gradients** for the app shell, sidebar, hero and panels.
- **Teal / turquoise accent** (`#4fd1c5`, `#2ec4b6`) for eyebrows, active navigation, key accents and primary buttons.
- **White elegant serif display headings** using a system serif stack (Iowan Old Style / Palatino / Georgia) — no external font downloads.
- **Muted blue secondary text** (`#96b0cb`) and light blue borders.
- **Dark navy surfaces** across the app shell and pages, with light register tables for operational data; Data Health and Methodology use dark panels with subtle borders and teal accents.
- No external frameworks, fonts, CDNs or chart libraries. Charts are hand-built SVG/HTML.

Colour tokens live in `:root` in `styles.css`. Do not introduce graphite/emerald/purple themes.

## 2. Architecture

- A dependency-free single-page app (vanilla HTML/CSS/JS) served by the existing FastAPI app.
- `app/main.py` mounts `StaticFiles` at `/dashboard` and redirects `/` → `/dashboard/`.
- All data is fetched from the same-origin REST API (`/api/v1`) — no hardcoded metrics or fake chart data.
- Hash routing: `#overview`, `#shipments`, `#shipment/<id>`, `#risk`, `#alerts`, `#data-health`, `#methodology`.

## 3. Pages

| Page | Contents |
|---|---|
| **Overview** | KPI grid (total, on-time rate, late, high-risk, open alerts, active), volume/on-time trend, historical delivery-status donut (simulated shipments excluded), risk distribution, alerts by severity, regional performance table, recent high-risk shipments. |
| **Shipments** | Server-side search, status/delivery filters, sortable columns, pagination. Detail page with record, rule risk index, event timeline, alerts, and an on-demand delay prediction. |
| **Risk & Predictions** | Model card (version, trained-at, prediction point, feature count, target definition, held-out metrics with percentages except Brier, limitations), risk KPIs, latest rule-based assessments with category filter. Predictions are labelled separately from observed outcomes. |
| **Alerts** | Register with status/severity filters, alert detail with evidence JSON, and acknowledge/resolve actions persisted through the API (409 on invalid transitions). |
| **Data Health** | Provenance counts (historical/simulated), ingestion runs and failed checks, events/weather counts, risk assessments, model availability, freshness. |
| **Methodology** | Dataset source/licence, KPI definitions, risk-index explanation, model summary and limitations. |

## 4. Data provenance

- **Historical** vs **simulated** origins are shown as badges on rows and detail views.
- Simulated events are labelled `simulator`; the UI never claims live carrier/GPS tracking.
- **Predicted** values (delay probability, risk index) are visually separated from **observed** outcomes (delivery status, timeline).
- Missing values render as `—`, never as zero.

## 5. States, accessibility and responsiveness

- **Loading skeletons** for KPIs, charts and tables.
- **Empty** states for no data, **error** states with retry, and a **stale/ historical snapshot** banner from data health.
- Partial-data handling on shipment detail (`Promise.allSettled`) so a missing risk assessment or model does not block the page.
- Keyboard: skip link, focus-visible outlines, real buttons/links, sortable headers exposed via `aria-sort`, form labels, `aria-live` status region, Escape closes the mobile nav.
- Responsive: sidebar becomes an off-canvas drawer ≤1080px; grids collapse to one column on small screens; tables scroll horizontally.

## 6. Running

```powershell
docker compose up -d db
python -m alembic upgrade head          # includes Phase 6 reporting views
python -m pipelines.ingestion.run       # if not already loaded
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/dashboard/>. The API docs remain at `/docs`.

## 7. Backend endpoints used

- `GET /api/v1/dashboard/overview`, `GET /api/v1/dashboard/data-health`
- `GET /api/v1/shipments` (search `q`, filters, `sort`, `order`), `/{id}`, `/{id}/events`
- `GET /api/v1/risks/latest`, `GET /api/v1/shipments/{id}/risk`
- `GET /api/v1/model/info`, `POST /api/v1/predictions/delay`
- `GET /api/v1/alerts`, `GET /api/v1/alerts/{id}`, `PATCH /api/v1/alerts/{id}`

## 8. Limitations

- The dataset has no supplier, warehouse, inventory, GPS or live carrier data; those views are intentionally absent.
- KPI populations are documented in `Docs/reporting.md`; historical delivery KPIs use observed historical outcomes only.
- The risk index is a heuristic 0–100 score, not a probability; the delay model is an uncalibrated estimate with recorded limitations.
- Visual verification was performed with headless Chrome screenshots at 1440, 1024, 760 and 520px plus code/HTTP review.

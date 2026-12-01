# SupplyChainIQ — UI/UX Specification

**Document:** `uiux.md`  
**Product:** SupplyChainIQ — Real-Time Supply Chain Disruption & Risk Intelligence Platform  
**Status:** MVP design specification  
**Audience:** Product, frontend, backend, data, and QA contributors

---

## 1. Purpose

This document defines the user experience, information architecture, page layouts, interaction patterns, visual system, and accessibility expectations for SupplyChainIQ.

The interface should feel like a professional supply-chain operations control tower: information-dense but readable, operational rather than decorative, and designed to help users quickly answer:

1. What is happening across the supply chain?
2. Which shipments or suppliers need attention?
3. Why has an item been flagged as risky?
4. What action should an operator take next?
5. Is the information observed, historical, simulated, or predicted?

The UI must not imply that simulated shipment events are live carrier or GPS feeds.

## 2. Product UX principles

- **Action before decoration:** prioritize exceptions, risk, and next actions over vanity metrics.
- **Explain every risk:** show the factors behind a risk score or alert.
- **Show data provenance:** distinguish historical records, simulated events, external API observations, and model predictions.
- **Progressive disclosure:** show a concise summary first; expose detailed timelines, features, and diagnostics on demand.
- **Consistent definitions:** metric names, filters, date ranges, and status labels must mean the same thing across pages.
- **Operational freshness:** show the latest update time and whether data ingestion is healthy.
- **Graceful degradation:** if a model, weather API, or simulator is unavailable, core shipment monitoring must still work.
- **No false precision:** heuristic risk scores must be labeled as scores, not probabilities. Model probabilities must be labeled as model estimates.

## 3. Primary users and jobs to be done

| User | Primary questions | Main tasks |
|---|---|---|
| Operations analyst | Which shipments need attention now? | Review exceptions, inspect timelines, acknowledge alerts |
| Supply-chain manager | How is delivery performance changing? | Compare KPIs, identify bottlenecks, review suppliers |
| Procurement/supplier manager | Which suppliers are unreliable? | Compare supplier performance and investigate late deliveries |
| Project evaluator/demo viewer | Does the system work end to end? | Follow a shipment, inspect evidence, understand the prediction |

The MVP does not need separate role-specific applications. Use one interface with clear navigation and role-appropriate information.

## 4. Information architecture

Primary navigation:

1. **Overview** — network-level health and priority exceptions.
2. **Shipments** — searchable shipment register and shipment detail.
3. **Suppliers** — supplier scorecards and delivery performance.
4. **Alerts** — active and historical operational alerts.
5. **Risk & Predictions** — explainable risk assessments and delay predictions.
6. **Data Health** — ingestion status, data quality, source freshness.
7. **About / Methodology** — metric definitions, model limitations, data provenance.

Recommended MVP build order:
- Overview
- Shipments list and shipment detail
- Alerts
- Suppliers
- Data Health
- Risk & Predictions
- Methodology

If inventory data is not sufficiently supported by the selected dataset, do not display an inventory page or stockout KPI.

## 5. Global application shell

### 5.1 Desktop layout

- Fixed or sticky left sidebar: approximately 232–256 px.
- Top application bar: product name, environment/data-mode indicator, global date range where relevant, last-updated time, and user/profile placeholder if authentication is added.
- Main content: fluid width with a sensible maximum content width.
- Page content: consistent 24 px outer spacing on desktop, reducing on smaller screens.
- Use a 12-column grid where useful; KPI cards should wrap cleanly.

### 5.2 Sidebar content

- SupplyChainIQ logo/wordmark
- Overview
- Shipments
- Suppliers
- Alerts (show active count when available)
- Risk & Predictions
- Data Health
- Methodology

The active route must be visually distinct. Icons are supplementary; every navigation item must retain a readable text label.

### 5.3 Global status indicators

Always make the data mode clear:
- `Historical data`
- `Simulated events`
- `External weather data` (only when fetched successfully)
- `Model prediction`

Do not use a generic “LIVE” badge unless a real live feed is connected. For the simulator, use wording such as **Simulation running** or **Latest simulated event**.

Display:
- Last successful ingestion time
- Latest event time, where applicable
- Data source / mode
- API or pipeline warning when data is stale or unavailable

## 6. Page specifications

## 6.1 Overview dashboard

**Goal:** Let an operations user understand network health and identify the most urgent exceptions within a few seconds.

### Layout

**Header**
- Title: `Supply Chain Overview`
- Subtitle: `Monitor shipment performance, disruptions, and operational risk`
- Date-range selector (only if metrics are genuinely date-filterable)
- Data-mode label and last-updated timestamp

**KPI row**
Use four to six cards, depending on data availability:
- Total shipments in selected scope
- Active shipments
- On-time delivery rate
- Delayed shipments
- Open critical/high alerts
- Average delay (days or hours; state the unit)

Every KPI needs:
- Clear title
- Value
- Comparison period only when a valid comparison is computed
- Tooltip or info text defining its calculation
- Empty/unavailable state when data is missing

**Main visual row**
- Shipment status distribution
- Delivery performance trend over time
- Risk distribution by severity

**Operational exceptions**
A prominent table showing shipments requiring attention:
- Shipment ID
- Origin → destination
- Supplier
- Current status
- Expected delivery
- Delay / inactivity indicator
- Risk level
- Last event time
- Action: `View shipment`

Sort by urgency, not alphabetically by default.

**Supplier snapshot**
A compact table or bar chart for suppliers with the weakest on-time performance, with sample size visible.

### Interactions
- Selecting a KPI may apply a relevant filter to the shipment list.
- Selecting a chart segment filters the relevant data where feasible.
- Clicking a shipment opens its detail page.
- A visible `View all alerts` action opens the alert register.

### Avoid
- Decorative maps without meaningful route or coordinate data.
- Arbitrary percentage changes.
- Charts with no labels, units, or definitions.
- A risk score that appears precise but has no documented calculation.

## 6.2 Shipments register

**Goal:** Find and investigate a specific shipment or a group of shipments.

### Controls
- Search by shipment ID, supplier, origin, or destination (only fields supported by the API)
- Filters: status, risk severity, supplier, date range, delayed/overdue
- Sort: expected delivery, last event time, risk score, shipment ID
- Clear filters
- Export only if export is implemented and access-controlled

### Table columns
- Shipment ID
- Supplier
- Origin
- Destination
- Shipment status
- Expected delivery
- Predicted delay or observed delay (keep these separate)
- Risk level
- Last event
- Details action

Use server-side pagination for large datasets. Preserve filter state when navigating back from a detail page if practical.

### Status vocabulary
Define and use a controlled set of statuses, for example:
- Planned
- Dispatched
- In transit
- At checkpoint
- Delivered
- Delayed
- Exception
- Cancelled

Map source dataset values into this vocabulary only through documented transformation rules. Do not silently discard unknown source statuses; show `Unknown` and log the mapping issue.

## 6.3 Shipment detail

**Goal:** Explain the current state and history of one shipment.

### Header
- Shipment ID
- Current status
- Risk severity
- Origin → destination
- Supplier
- Expected delivery date
- Actual delivery date, only after delivery

### Summary cards
- Time in transit
- Expected vs actual delivery
- Delay estimate (clearly labeled as predicted or observed)
- Latest event time

### Event timeline
Show events in chronological order with:
- Event timestamp
- Event type/status
- Location, if present in source data
- Event description
- Source/provenance marker
- Late-arriving event indicator if event time differs materially from ingestion time

The timeline should make it clear whether events are historical records or generated by the simulator.

### Risk explanation panel
Show:
- Risk score and scale (for example, 0–100)
- Risk category
- Assessment timestamp
- Assessment type: rule-based or ML-based
- Top contributing factors
- Evidence used
- Recommended next step

Do not display a model explanation as causal proof. Use language such as “contributed to the model estimate” rather than “caused the delay.”

### Weather context
Only show weather context when a reliable location/time match exists. Include source and observation time. If the data is approximate or based on a simulated route location, state that clearly.

## 6.4 Suppliers

**Goal:** Compare supplier delivery performance without hiding sample size or data quality.

### Supplier overview
- Number of suppliers in scope
- Supplier on-time delivery rate
- Average observed delay
- Shipments per supplier
- Suppliers with repeated exceptions

### Supplier table
- Supplier name / ID
- Shipment count
- On-time delivery rate
- Average delay
- Late shipment count
- Open alerts
- Performance trend (only with enough time-series data)

### Supplier detail
- Performance summary
- Shipment history
- Delay distribution
- Common exception categories
- Related alerts

Always show the denominator for rates (for example, `82% (41 of 50 shipments)`). Avoid ranking suppliers with very small sample sizes as if the comparison were conclusive.

## 6.5 Alerts

**Goal:** Turn detected exceptions into traceable, actionable work.

### Alert list
Columns:
- Alert ID
- Severity
- Alert type
- Related shipment/supplier
- Summary
- Created time
- Status (New, Acknowledged, Resolved, Dismissed)
- Assigned owner, if assignment exists

Filters:
- Severity
- Alert type
- Status
- Created date
- Related supplier or shipment

### Alert detail / drawer
- Alert summary
- Triggering rule or assessment
- Evidence and relevant thresholds
- Related shipment/supplier links
- Created and updated timestamps
- Status history
- Acknowledge / resolve / dismiss actions, if supported

Require confirmation for destructive or irreversible actions. Record status changes in the backend with actor and timestamp when authentication is implemented.

### Severity semantics
- Critical: immediate operational attention
- High: prompt investigation
- Medium: review during normal operations
- Low: informational

Document exact thresholds and rule logic in the Methodology page. Do not assign severity arbitrarily in frontend code.

## 6.6 Risk & Predictions

**Goal:** Help users understand what the system estimates and why.

### Risk overview
- Number of shipments assessed
- Risk-level distribution
- Delay prediction summary, if model is available
- Model version and last training/evaluation date

### Prediction detail
For each prediction, show:
- Estimated probability of delay, only if the model output is calibrated or clearly described as an uncalibrated model score
- Predicted class or risk band
- Prediction timestamp
- Model version
- Features available at prediction time
- Top explanation factors, if a valid explainability method is implemented
- Evaluation metrics and validation period

### Model transparency
Provide a compact methodology panel:
- Target definition
- Prediction horizon / decision point
- Training data period
- Validation approach
- Metrics (for example precision, recall, F1, ROC-AUC where appropriate)
- Known limitations
- Data leakage safeguards

If the model is not trained or the model service is unavailable, show a clear unavailable state and continue to show rule-based monitoring.

## 6.7 Data Health

**Goal:** Make data reliability visible rather than hiding ingestion failures.

### Sections
- Source registry: source name, source type, provenance, refresh method
- Ingestion runs: start/end time, status, rows read/accepted/rejected
- Data quality checks: missing IDs, duplicate events, invalid timestamps, unknown statuses, impossible date ordering
- Latest successful update
- API/simulator connection state
- Error summaries with safe, non-sensitive messages

Show the difference between:
- Event time: when the operational event reportedly happened
- Ingestion time: when SupplyChainIQ received or processed it

Do not expose credentials, tokens, stack traces, or internal secrets in the UI.

## 6.8 Methodology / About

Include:
- Product purpose and scope
- Data sources and licenses
- Historical vs simulated vs external vs predicted data definitions
- KPI formulas
- Risk score definition and thresholds
- ML target and validation method
- Known limitations
- Build/version information

This page is especially important for academic evaluation and technical demonstrations.

## 7. Visual design system

### 7.1 Visual direction

Use a restrained enterprise analytics aesthetic:
- Neutral dark navy or charcoal navigation
- Light neutral page background
- White or near-white content surfaces
- One primary blue accent for navigation and primary actions
- Semantic status colors used consistently
- Minimal gradients and shadows
- Clear typography and generous spacing

Suggested palette (tokens may be adjusted during implementation):

| Token | Suggested value | Use |
|---|---|---|
| App background | `#F5F7FA` | Main canvas |
| Surface | `#FFFFFF` | Cards and tables |
| Sidebar | `#111827` | Navigation |
| Primary | `#2563EB` | Primary actions and links |
| Text | `#111827` | Main text |
| Muted text | `#64748B` | Secondary text |
| Border | `#E2E8F0` | Dividers and outlines |
| Critical | `#DC2626` | Critical alerts |
| High | `#EA580C` | High severity |
| Medium | `#D97706` | Medium severity |
| Low / success | `#16A34A` | Low severity / healthy state |

Do not rely on color alone. Pair status colors with text labels and, where useful, icons.

### 7.2 Typography
- Use a readable sans-serif family such as Inter or the platform system font.
- Page title: 24–30 px.
- Section title: 16–20 px.
- Body: 14–16 px.
- Table text: 13–14 px, with adequate line height.
- KPI values: 26–34 px.
- Use tabular numerals for metrics and timestamps where available.

### 7.3 Components
Create reusable components:
- AppShell / Sidebar / Topbar
- PageHeader
- KpiCard
- StatusBadge
- SeverityBadge
- DataFreshnessIndicator
- FilterBar
- SearchInput
- DataTable
- EmptyState
- ErrorState
- LoadingSkeleton
- ChartCard
- EventTimeline
- RiskExplanation
- AlertStatusControl
- DataSourceLabel
- Pagination

Use consistent border radius (8–12 px), spacing, and focus styles. Avoid excessive card nesting.

## 8. Interaction and state behavior

Every data-driven page must define the following states:

### Loading
- Use skeletons for cards and tables.
- Avoid replacing the entire page with a spinner when only one section is loading.

### Empty
- Explain why there is no data.
- Distinguish “no records match these filters” from “no data has been ingested yet.”
- Provide a clear reset-filter action when relevant.

### Error
- Show a concise error message and retry action where safe.
- Preserve the rest of the page if only one data panel fails.
- Never display raw stack traces or secrets.

### Stale data
- Show the last successful update and a stale warning based on a documented freshness threshold.
- Do not imply that stale values are current.

### Partial data
- Label incomplete or unavailable metrics.
- Do not substitute zero for missing values unless zero is genuinely measured.

### Filtering
- Filters should update the table and related summary values consistently.
- Show active filters and provide a clear-all action.
- Keep filter labels and units explicit.

### Destructive or state-changing actions
- Confirm actions such as dismissing an alert when appropriate.
- Show success/failure feedback only after the backend responds.
- Prevent duplicate submissions while a request is in progress.

## 9. Responsive behavior

Desktop is the primary MVP target, but the UI should remain usable on tablets and mobile.

- Desktop: full sidebar and multi-column dashboard.
- Tablet: collapsible sidebar; KPI cards wrap; tables may scroll horizontally.
- Mobile: compact navigation, one-column cards, stacked filters, simplified charts.
- On small screens, prioritize alert severity, shipment ID, status, and next action.
- Do not hide essential status or provenance information on mobile.

## 10. Accessibility

Target WCAG 2.2 AA practices where feasible:
- Sufficient text/background contrast.
- Keyboard-accessible navigation, filters, dialogs, and table actions.
- Visible keyboard focus.
- Semantic headings and landmarks.
- Form fields with persistent labels.
- Accessible names for icon-only controls.
- Chart summaries or equivalent tabular data.
- Status communicated through text, not color alone.
- Respect reduced-motion preferences.
- Do not use color combinations as the only way to distinguish chart series.

## 11. Chart and metric conventions

Every chart must have:
- Descriptive title
- Axis labels and units
- Date range or grouping interval
- Legend when multiple series exist
- Tooltip values with units
- Empty state
- Source/definition link where the metric could be ambiguous

Recommended charts:
- Shipment status distribution: bar or donut
- On-time delivery trend: line
- Delay distribution: histogram or bar
- Supplier on-time comparison: horizontal bar with shipment counts
- Risk severity distribution: bar
- Shipment event history: timeline, not a pie chart

Metric definitions must be centralized and reconciled with SQL/reporting views.

Suggested definitions (confirm against actual dataset before implementation):
- **On-time delivery rate:** delivered shipments whose actual delivery timestamp is on or before the expected delivery timestamp divided by delivered shipments with both timestamps available.
- **Observed delay:** actual delivery timestamp minus expected delivery timestamp for delivered shipments.
- **Overdue active shipment:** shipment not delivered whose expected delivery time has passed.
- **Active shipment:** shipment not in a terminal state such as Delivered or Cancelled.
- **Open alert:** alert whose status is not Resolved or Dismissed.

Do not calculate delivery performance using incomplete or unverified timestamps.

## 12. UX analytics and usability checks

For a project demo, validate these tasks with a new user:
1. Find the number of delayed shipments.
2. Identify the highest-priority alert.
3. Open a shipment and explain why it is risky.
4. Review its event history and identify the latest event.
5. Find the supplier with the weakest delivery performance and check its sample size.
6. Determine whether the data is historical or simulated.
7. Find the last successful ingestion and identify any data-quality warning.

Success criteria:
- Users can locate a delayed shipment without guidance.
- A user can explain the reason for a risk flag using visible evidence.
- Users can distinguish observed delay from predicted delay.
- Users can identify whether data is simulated, historical, or externally sourced.
- No key page silently presents missing data as zero.

## 13. Suggested frontend implementation

The final frontend framework should follow the architecture decision in `techstack.md`. If using a Python-first MVP, Streamlit can provide a quick operations interface. If a richer production-style web application is desired, use a dedicated frontend (for example React/Next.js) consuming the FastAPI API.

Keep the frontend separate from business logic:
- UI components render API responses.
- Backend owns calculations, alert rules, risk scoring, and prediction logic.
- Shared API schemas define field names and types.
- Do not duplicate KPI formulas independently in frontend code.
- Keep loading, empty, error, and stale states consistent.

Suggested component organization:

```text
frontend/
├── src/
│   ├── app/                 # Routes/pages
│   ├── components/
│   │   ├── layout/
│   │   ├── dashboard/
│   │   ├── shipments/
│   │   ├── suppliers/
│   │   ├── alerts/
│   │   └── shared/
│   ├── features/
│   ├── services/            # API client
│   ├── hooks/
│   ├── types/
│   └── styles/
└── README.md
```

This is a conceptual structure; adapt it to the selected framework rather than creating unused folders.

## 14. MVP acceptance checklist

- [ ] Sidebar navigation works and active page is clear.
- [ ] Overview shows only metrics supported by validated data.
- [ ] Every KPI has a documented definition.
- [ ] Shipment list supports search, filters, sorting, and pagination.
- [ ] Shipment detail shows a traceable event timeline.
- [ ] Historical and simulated events are visibly distinguished.
- [ ] Alerts show severity, trigger evidence, and status.
- [ ] Risk explanation distinguishes rule-based scores from ML estimates.
- [ ] Supplier comparisons include shipment counts.
- [ ] Data Health shows ingestion freshness and quality results.
- [ ] Loading, empty, error, stale, and partial-data states are implemented.
- [ ] Layout is usable on desktop and tablet.
- [ ] Keyboard focus and text contrast are checked.
- [ ] No unsupported “live GPS” or real-time carrier claims appear.
- [ ] Dashboard figures reconcile with backend/API or SQL results.

## 15. Design decisions to finalize after dataset audit

Do not lock these until the actual dataset and backend capabilities are known:
- Exact KPI list and formulas
- Available shipment statuses
- Whether origin/destination can be shown on a map
- Whether supplier identity and shipment counts are reliable
- Whether inventory exposure is supported
- Whether delay predictions can be generated without leakage
- Whether weather context can be matched to a shipment location and time
- Whether user assignment and alert ownership are in MVP scope

**Design rule:** if the data cannot support a UI element truthfully, omit it or label it as a clearly identified simulation. A smaller trustworthy control tower is better than a visually impressive but misleading dashboard.

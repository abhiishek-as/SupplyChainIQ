'use strict';

/* SupplyChainIQ control tower — vanilla JS SPA.
   All values are rendered from the FastAPI backend; no fabricated metrics. */

const API = '/api/v1';

const state = {
  shipments: { q: '', status: '', delivery: '', limit: 25, offset: 0, sort: 'id', order: 'asc' },
  risk: { category: '', offset: 0, limit: 25 },
  alerts: { status: '', severity: '', offset: 0, limit: 25, selected: null },
  modelInfo: null,
  overview: null,
};

/* ----------------------------- helpers ----------------------------- */

const nf = new Intl.NumberFormat();

function qs(id) { return document.getElementById(id); }

function esc(value) {
  return String(value === null || value === undefined ? '' : value).replace(
    /[&<>"']/g,
    (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch])
  );
}

function pretty(value) {
  if (value === null || value === undefined || value === '') return '—';
  return String(value).replace(/_/g, ' ');
}

function fmtNum(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return nf.format(Number(value));
}

function fmtPct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return (Number(value) * 100).toFixed(1) + '%';
}

function fmtDate(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function fmtDateShort(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: '2-digit' });
}

function fmtMonth(value) {
  if (!value) return '—';
  const [year, month] = String(value).split('-');
  const d = new Date(Date.UTC(Number(year), Number(month) - 1, 1));
  return d.toLocaleDateString(undefined, { month: 'short', year: 'numeric', timeZone: 'UTC' });
}

async function api(path, { method = 'GET', body, query } = {}) {
  let url = API + path;
  if (query) {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== '') params.set(key, value);
    }
    const qsText = params.toString();
    if (qsText) url += '?' + qsText;
  }
  const options = { method, headers: { Accept: 'application/json' } };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(url, options);
  } catch (networkError) {
    const err = new Error('Network error — is the API running?');
    err.status = 0;
    throw err;
  }
  const text = await response.text();
  let data = null;
  if (text) { try { data = JSON.parse(text); } catch { data = text; } }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    if (data && typeof data === 'object' && data.detail) {
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } else if (typeof data === 'string' && data) {
      detail = data;
    }
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }
  return data;
}

let toastTimer;
function toast(message, kind = '') {
  const el = qs('toast');
  el.textContent = message;
  el.className = 'toast ' + kind;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4200);
}

const tooltip = () => qs('tooltip');
function showTip(html, x, y) {
  const el = tooltip();
  el.innerHTML = html;
  el.hidden = false;
  const rect = el.getBoundingClientRect();
  const gap = 14;
  let left = x + gap;
  let top = y + gap;
  if (left + rect.width > window.innerWidth - 8) left = x - rect.width - gap;
  if (top + rect.height > window.innerHeight - 8) top = y - rect.height - gap;
  el.style.left = Math.max(8, left) + 'px';
  el.style.top = Math.max(8, top) + 'px';
}
function hideTip() { tooltip().hidden = true; }

function skeleton(host, count = 3, variant = 'rows') {
  if (!host) return;
  host.innerHTML = `<div class="skeleton-stack">${Array.from({ length: count }, () => `<div class="skeleton ${variant}"></div>`).join('')}</div>`;
}

function empty(host, title, message) {
  if (!host) return;
  host.innerHTML = `<div class="empty"><strong>${esc(title)}</strong><span>${esc(message || '')}</span></div>`;
}

function errorState(host, err, retry) {
  if (!host) return;
  host.innerHTML = `<div class="state error" role="alert"><strong>Unable to load</strong><span>${esc(err && err.message ? err.message : 'Unknown error')}</span>${retry ? '<button class="btn ghost small" type="button" data-retry>Retry</button>' : ''}</div>`;
  const button = host.querySelector('[data-retry]');
  if (button && retry) button.addEventListener('click', retry);
}

function banner(host, kind, title, message) {
  if (!host) return;
  host.innerHTML = `<div class="banner ${kind || ''}"><div><strong>${esc(title)}</strong> ${esc(message || '')}</div></div>`;
}

/* ----------------------------- badges ----------------------------- */

const STATUS_TONE = {
  delivered: 'teal', canceled: 'grey', in_transit: 'blue', delay_reported: 'rose',
  weather_risk: 'amber', out_for_delivery: 'blue', arrived_at_warehouse: 'blue',
  picked_up: 'blue', created: 'grey', unknown: 'grey',
};
const DELIVERY_TONE = {
  'Late delivery': 'rose', 'Shipping on time': 'teal',
  'Advance shipping': 'teal', 'Shipping canceled': 'grey',
};
const SEVERITY_TONE = { critical: 'rose', high: 'rose', medium: 'amber', low: 'blue' };
const RISK_TONE = { critical: 'rose', high: 'rose', medium: 'amber', low: 'teal', insufficient_data: 'grey' };
const ORIGIN_TONE = { historical: 'blue', simulated: 'amber', external: 'teal', predicted: 'blue' };

function badge(text, tone) {
  return `<span class="badge ${tone || 'grey'}">${esc(pretty(text))}</span>`;
}
function statusBadge(status) { return badge(status, STATUS_TONE[status] || 'grey'); }
function deliveryBadge(status) { return status ? badge(status, DELIVERY_TONE[status] || 'grey') : '—'; }

/* ----------------------------- KPI cards ----------------------------- */

function renderKpiCards(host, cards) {
  if (!host) return;
  host.removeAttribute('aria-busy');
  host.innerHTML = cards.map((card) => `
    <article class="kpi-card ${card.cardTone || ''}">
      <div class="kpi-label">${esc(card.label)}</div>
      <div class="kpi-value ${card.tone || ''}">${esc(card.value)}</div>
      <div class="kpi-sub">${esc(card.sub || '')}</div>
    </article>`).join('');
}

function renderOverviewKpis(kpis) {
  renderKpiCards(qs('overview-kpis'), [
    { label: 'Total shipments', value: fmtNum(kpis.total_shipments), sub: `${fmtNum(kpis.historical_shipments)} historical · ${fmtNum(kpis.simulated_shipments)} simulated` },
    { label: 'On-time delivery', value: fmtPct(kpis.on_time_rate), sub: `${fmtNum(kpis.historical_delivered)} observed deliveries`, tone: 'teal' },
    { label: 'Late shipments', value: fmtNum(kpis.late_shipments), sub: `${fmtPct(kpis.late_rate)} of observed deliveries` },
    { label: 'High-risk shipments', value: fmtNum(kpis.high_risk_shipments), sub: 'Rule-based risk index: high + critical', tone: 'risk' },
    { label: 'Open alerts', value: fmtNum(kpis.open_alerts), sub: 'Open or acknowledged', tone: 'alert' },
    { label: 'Active shipments', value: fmtNum(kpis.active_shipments), sub: 'Non-terminal operational shipments' },
  ]);
}

/* ----------------------------- charts ----------------------------- */

function renderTrend(points) {
  const host = qs('overview-trend');
  if (!points || !points.length) {
    empty(host, 'No delivery trend', 'Run ingestion to populate historical deliveries.');
    return;
  }
  const W = 760, H = 250;
  const pad = { l: 46, r: 18, t: 16, b: 34 };
  const max = Math.max(1, ...points.map((p) => p.shipments));
  const n = points.length;
  const x = (i) => pad.l + (n === 1 ? 0 : (i * (W - pad.l - pad.r)) / (n - 1));
  const y = (v) => pad.t + (H - pad.t - pad.b) * (1 - v / max);

  let grid = '';
  for (let g = 0; g <= 4; g += 1) {
    const value = Math.round((max * g) / 4);
    const yy = y(value);
    grid += `<line class="chart-grid-line" x1="${pad.l}" y1="${yy}" x2="${W - pad.r}" y2="${yy}"/>`;
    grid += `<text class="chart-axis-label" x="${pad.l - 10}" y="${yy + 3}" text-anchor="end">${fmtNum(value)}</text>`;
  }
  const step = Math.max(1, Math.ceil(n / 6));
  let xlabels = '';
  points.forEach((p, i) => {
    if (i % step === 0 || i === n - 1) {
      xlabels += `<text class="chart-axis-label" x="${x(i)}" y="${H - 10}" text-anchor="middle">${esc(fmtMonth(p.month))}</text>`;
    }
  });
  const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(p.shipments).toFixed(1)}`).join(' ');
  const area = `M${x(0).toFixed(1)},${(H - pad.b)} L` +
    points.map((p, i) => `${x(i).toFixed(1)},${y(p.shipments).toFixed(1)}`).join(' L') +
    ` L${x(n - 1).toFixed(1)},${(H - pad.b)} Z`;
  const dots = points.map((p, i) =>
    `<circle class="chart-dot" cx="${x(i)}" cy="${y(p.shipments)}" r="4" tabindex="0" role="img" data-i="${i}" aria-label="${esc(fmtMonth(p.month))}: ${fmtNum(p.shipments)} deliveries"></circle>`
  ).join('');

  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Monthly delivered shipment volume">
    <defs><linearGradient id="areaGradient" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#2ec4b6" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#2ec4b6" stop-opacity="0"/>
    </linearGradient></defs>
    ${grid}${xlabels}
    <path class="chart-area" d="${area}"/>
    <path class="chart-line-path" d="${line}"/>
    ${dots}
  </svg>`;

  host.querySelectorAll('.chart-dot').forEach((dot) => {
    const p = points[Number(dot.dataset.i)];
    const html = `<strong>${esc(fmtMonth(p.month))}</strong><br>Deliveries: ${fmtNum(p.shipments)}<br>On-time: ${fmtPct(p.on_time_rate)}<br>Late: ${fmtPct(p.late_rate)}<br>Avg delay (late): ${p.avg_delay_days == null ? '—' : esc(p.avg_delay_days) + ' d'}`;
    dot.addEventListener('mouseenter', (e) => showTip(html, e.clientX, e.clientY));
    dot.addEventListener('mousemove', (e) => showTip(html, e.clientX, e.clientY));
    dot.addEventListener('mouseleave', hideTip);
    dot.addEventListener('focus', () => { const r = dot.getBoundingClientRect(); showTip(html, r.left + r.width / 2, r.bottom); });
    dot.addEventListener('blur', hideTip);
  });
}

function donutColor(label) {
  return ({
    'Late delivery': '#f2758f', 'Advance shipping': '#4fd1c5', 'Shipping on time': '#6d9bff',
    'Shipping canceled': '#6f8aa8', late: '#f2758f', high: '#f2758f', medium: '#f6c177',
    low: '#4fd1c5', insufficient_data: '#6f8aa8', critical: '#f2758f',
  })[label] || '#4fd1c5';
}

function renderStatusDonut(items) {
  const host = qs('overview-status');
  const rows = (items || []).filter((i) => i.value > 0);
  const total = rows.reduce((sum, i) => sum + i.value, 0);
  if (!total) { empty(host, 'No outcomes', 'Delivery outcomes appear after ingestion.'); return; }
  const r = 70, c = 2 * Math.PI * r;
  let offset = 0, segs = '';
  rows.forEach((item, idx) => {
    const len = (item.value / total) * c;
    segs += `<circle cx="90" cy="90" r="${r}" fill="none" stroke="${donutColor(item.label)}" stroke-width="20" stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-offset}" transform="rotate(-90 90 90)" data-i="${idx}" tabindex="0" role="img" aria-label="${esc(item.label)}: ${fmtNum(item.value)}"></circle>`;
    offset += len;
  });
  const legend = rows.map((item) => {
    const pct = total ? Math.round((item.value / total) * 100) : 0;
    return `<li><span class="swatch" style="background:${donutColor(item.label)}"></span><span>${esc(item.label)}</span><span class="val">${fmtNum(item.value)}<span class="pct">${pct}%</span></span></li>`;
  }).join('');
  host.innerHTML = `<div class="donut-wrap">
    <svg class="donut-chart" viewBox="0 0 180 180" role="img" aria-label="Historical delivery status distribution">
      <circle cx="90" cy="90" r="${r}" fill="none" stroke="rgba(126,166,214,.12)" stroke-width="20"/>
      ${segs}
      <text class="donut-center" x="90" y="86" text-anchor="middle" font-size="26" fill="#fff">${fmtNum(total)}</text>
      <text class="donut-center-sub" x="90" y="106" text-anchor="middle">historical shipments</text>
    </svg>
    <ul class="donut-legend">${legend}</ul>
  </div>`;
  host.querySelectorAll('circle[data-i]').forEach((seg) => {
    const item = rows[Number(seg.dataset.i)];
    const pct = total ? Math.round((item.value / total) * 100) : 0;
    const html = `<strong>${esc(item.label)}</strong><br>${fmtNum(item.value)} shipments · ${pct}%`;
    seg.addEventListener('mouseenter', (e) => showTip(html, e.clientX, e.clientY));
    seg.addEventListener('mousemove', (e) => showTip(html, e.clientX, e.clientY));
    seg.addEventListener('mouseleave', hideTip);
    seg.addEventListener('focus', () => { const b = seg.getBoundingClientRect(); showTip(html, b.left + b.width / 2, b.bottom); });
    seg.addEventListener('blur', hideTip);
  });
}

function renderBars(hostId, items, options = {}) {
  const host = qs(hostId);
  if (!items || !items.length) {
    empty(host, 'Nothing to show', options.empty || 'No records yet.');
    return;
  }
  const max = Math.max(1, ...items.map((i) => i.value));
  host.innerHTML = `<div class="bars">${items.map((item) => {
    let tone = 'teal';
    if (options.toneBy === 'risk') tone = RISK_TONE[item.label] || 'grey';
    if (options.toneBy === 'severity') tone = SEVERITY_TONE[item.label] || 'grey';
    const width = Math.max(2, Math.round((item.value / max) * 100));
    return `<div class="bar-row" tabindex="0" title="${esc(pretty(item.label))}: ${fmtNum(item.value)}" aria-label="${esc(pretty(item.label))}: ${fmtNum(item.value)}">
      <span class="bar-label">${esc(pretty(item.label))}</span>
      <span class="bar-track"><span class="bar-fill ${tone}" style="width:${width}%"></span></span>
      <span class="bar-value">${fmtNum(item.value)}</span>
    </div>`;
  }).join('')}</div>`;
}

function renderRegions(regions) {
  const host = qs('overview-regions');
  if (!regions || !regions.length) {
    empty(host, 'No regional data', 'Regional performance needs historical delivery outcomes.');
    return;
  }
  host.innerHTML = `<table class="data regional-table">
    <caption class="visually-hidden">Regional delivery performance for historical observed deliveries</caption>
    <colgroup><col><col><col><col><col></colgroup>
    <thead><tr>
      <th scope="col" class="region-head">Region</th>
      <th scope="col" class="num">Shipments</th>
      <th scope="col" class="num">Late</th>
      <th scope="col" class="num">On-time</th>
      <th scope="col" class="num">Avg delay</th>
    </tr></thead><tbody>
      ${regions.map((r) => `<tr>
        <td class="region-cell">${esc(r.region || '—')}</td>
        <td class="num strong">${fmtNum(r.shipments)}</td>
        <td class="num late-cell">${fmtNum(r.late_shipments)}</td>
        <td class="num rate-cell">${fmtPct(r.on_time_rate)}</td>
        <td class="num">${r.avg_delay_days == null ? '—' : esc(r.avg_delay_days) + ' d'}</td>
      </tr>`).join('')}
    </tbody></table>`;
}

function renderCritical(items) {
  const host = qs('overview-critical');
  if (!items || !items.length) { empty(host, 'No high-risk shipments', 'Run monitoring after seeding simulated fixtures to surface high/critical risk.'); return; }
  host.innerHTML = `<table class="data"><thead><tr>
      <th scope="col">Shipment</th><th scope="col">Order</th><th scope="col">Region</th>
      <th scope="col">Status</th><th scope="col">Risk</th><th scope="col">Assessed</th></tr></thead><tbody>
      ${items.map((s) => `<tr>
        <td><a href="#shipment/${s.shipment_id}">#${s.shipment_id}</a></td>
        <td>${esc(s.source_order_id ?? '—')}</td>
        <td>${esc(s.order_region || '—')}</td>
        <td>${statusBadge(s.current_status)}</td>
        <td>${badge(s.risk_category, RISK_TONE[s.risk_category] || 'grey')} <span class="panel-note">${s.risk_score == null ? '' : esc(s.risk_score)}</span></td>
        <td>${esc(fmtDate(s.assessed_at))}</td>
      </tr>`).join('')}
    </tbody></table>`;
}

/* ----------------------------- overview ----------------------------- */

async function loadOverview() {
  const kpis = qs('overview-kpis');
  kpis.setAttribute('aria-busy', 'true');
  skeleton(kpis, 6, 'kpi');
  skeleton(qs('overview-trend'), 1, 'chart');
  skeleton(qs('overview-status'), 1, 'chart');
  skeleton(qs('overview-risk'), 3);
  skeleton(qs('overview-alerts'), 3);
  skeleton(qs('overview-regions'), 2, 'rows');
  skeleton(qs('overview-critical'), 2, 'rows');
  qs('overview-banner').innerHTML = '';
  try {
    const data = await api('/dashboard/overview');
    state.overview = data;
    qs('overview-data-mode').textContent = data.data_mode;
    qs('overview-generated').textContent = 'Generated ' + fmtDate(data.generated_at);
    qs('generatedAt').textContent = 'Updated ' + fmtDate(data.generated_at);
    renderOverviewKpis(data.kpis);
    renderTrend(data.volume_trend);
    renderStatusDonut(data.delivery_status_distribution);
    renderBars('overview-risk', data.risk_distribution, { toneBy: 'risk', empty: 'No risk assessments yet. Run monitoring.' });
    renderBars('overview-alerts', data.alerts_by_severity, { toneBy: 'severity', empty: 'No active alerts.' });
    renderRegions(data.regions);
    renderCritical(data.recent_critical);
  } catch (err) {
    kpis.setAttribute('aria-busy', 'false');
    banner(qs('overview-banner'), 'error', 'Overview unavailable.', err.message);
    errorState(kpis, err, loadOverview);
    ['overview-trend', 'overview-status', 'overview-risk', 'overview-alerts', 'overview-regions', 'overview-critical'].forEach((id) => { qs(id).innerHTML = ''; });
  }
}

/* ----------------------------- shipments ----------------------------- */

function applyShipmentFilters() {
  state.shipments.q = qs('ship-q').value.trim();
  state.shipments.status = qs('ship-status').value;
  state.shipments.delivery = qs('ship-delivery').value;
  state.shipments.limit = Number(qs('ship-size').value);
  state.shipments.offset = 0;
  loadShipments();
}

function renderPager(hostId, page, onPrev, onNext) {
  const host = qs(hostId);
  const start = page.total ? page.offset + 1 : 0;
  const end = Math.min(page.offset + page.items.length, page.total);
  host.innerHTML = `<span class="pager-info">Showing ${fmtNum(start)}–${fmtNum(end)} of ${fmtNum(page.total)}</span>
    <div class="pager-actions">
      <button class="btn ghost small" type="button" data-prev ${page.offset <= 0 ? 'disabled' : ''}>Previous</button>
      <button class="btn ghost small" type="button" data-next ${end >= page.total ? 'disabled' : ''}>Next</button>
    </div>`;
  host.querySelector('[data-prev]').addEventListener('click', onPrev);
  host.querySelector('[data-next]').addEventListener('click', onNext);
}

async function loadShipments() {
  const host = qs('shipments-table');
  skeleton(host, 4, 'rows');
  qs('shipments-status').textContent = 'Loading shipments…';
  qs('ship-q').value = state.shipments.q;
  qs('ship-status').value = state.shipments.status;
  qs('ship-delivery').value = state.shipments.delivery;
  qs('ship-size').value = String(state.shipments.limit);
  const query = {
    limit: state.shipments.limit,
    offset: state.shipments.offset,
    sort: state.shipments.sort,
    order: state.shipments.order,
  };
  if (state.shipments.q) query.q = state.shipments.q;
  if (state.shipments.status) query.status = state.shipments.status;
  if (state.shipments.delivery) query.delivery_status = state.shipments.delivery;
  try {
    const data = await api('/shipments', { query });
    qs('shipments-status').textContent = `${fmtNum(data.total)} shipments match the current filters.`;
    renderShipmentsTable(data);
  } catch (err) {
    qs('shipments-status').textContent = '';
    errorState(host, err, loadShipments);
    qs('shipments-pager').innerHTML = '';
  }
}

function renderShipmentsTable(data) {
  const host = qs('shipments-table');
  if (!data.items.length) {
    empty(host, 'No shipments found', 'Adjust the filters or load the historical dataset.');
    qs('shipments-pager').innerHTML = '';
    return;
  }
  const columns = [
    { key: 'id', label: 'Shipment' },
    { key: 'source_order_id', label: 'Order' },
    { label: 'Mode' },
    { key: 'current_status', label: 'Status' },
    { key: 'delivery_status', label: 'Delivery' },
    { key: 'expected_delivery_at', label: 'Expected' },
    { label: 'Destination' },
    { label: 'Data' },
  ];
  const head = columns.map((col) => {
    if (!col.key) return `<th scope="col">${esc(col.label)}</th>`;
    const active = state.shipments.sort === col.key;
    const aria = active ? `aria-sort="${state.shipments.order === 'asc' ? 'ascending' : 'descending'}"` : '';
    const arrow = active ? (state.shipments.order === 'asc' ? '↑' : '↓') : '↕';
    return `<th scope="col" ${aria}><button class="sort-btn" type="button" data-sort="${col.key}">${esc(col.label)} <span class="arrow" aria-hidden="true">${arrow}</span></button></th>`;
  }).join('');
  const rows = data.items.map((s) => `<tr>
    <td class="cell-shipment"><a href="#shipment/${s.id}">#${s.id}</a></td>
    <td class="cell-order">${esc(s.source_order_id)}</td>
    <td class="cell-mode">${esc(s.shipping_mode || '—')}</td>
    <td class="cell-status">${statusBadge(s.current_status)}</td>
    <td class="cell-delivery">${deliveryBadge(s.delivery_status)}</td>
    <td class="cell-expected">${esc(fmtDateShort(s.expected_delivery_at))}</td>
    <td class="cell-destination">${esc(s.order_country || s.order_region || '—')}</td>
    <td class="cell-data">${badge(s.data_origin, ORIGIN_TONE[s.data_origin] || 'grey')}</td>
  </tr>`).join('');
  host.innerHTML = `<table class="data shipments-table"><caption class="visually-hidden">Shipment register</caption><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;
  host.querySelectorAll('[data-sort]').forEach((button) => {
    button.addEventListener('click', () => {
      const key = button.dataset.sort;
      if (state.shipments.sort === key) {
        state.shipments.order = state.shipments.order === 'asc' ? 'desc' : 'asc';
      } else {
        state.shipments.sort = key;
        state.shipments.order = 'asc';
      }
      state.shipments.offset = 0;
      loadShipments();
    });
  });
  renderPager(
    'shipments-pager', data,
    () => { state.shipments.offset = Math.max(0, state.shipments.offset - state.shipments.limit); loadShipments(); },
    () => { state.shipments.offset += state.shipments.limit; loadShipments(); }
  );
}

/* ----------------------------- shipment detail ----------------------------- */

async function loadShipmentDetail(id) {
  const summary = qs('shipment-summary');
  qs('shipment-title').textContent = 'Shipment #' + id;
  qs('shipment-sub').textContent = 'Loading shipment…';
  ['shipment-summary', 'shipment-risk', 'shipment-prediction', 'shipment-events', 'shipment-alerts'].forEach((key) => skeleton(qs(key), 2, 'rows'));
  qs('shipment-banner').innerHTML = '';
  try {
    const detail = await api('/shipments/' + id);
    qs('shipment-title').textContent = 'Shipment #' + detail.id;
    qs('shipment-sub').textContent = `Order ${detail.source_order_id} · ${pretty(detail.data_origin)} data`;
    qs('shipment-banner').innerHTML = `<div class="banner"><div>${badge(detail.data_origin, ORIGIN_TONE[detail.data_origin] || 'grey')} ${statusBadge(detail.current_status)} ${detail.delivery_status ? deliveryBadge(detail.delivery_status) : ''} <span class="panel-note" style="margin-left:8px">Observed record — not a live carrier feed.</span></div></div>`;
    renderShipmentSummary(detail);

    const [eventsRes, riskRes, alertsRes, modelRes] = await Promise.allSettled([
      api(`/shipments/${id}/events`, { query: { limit: 100 } }),
      api(`/shipments/${id}/risk`),
      api('/alerts', { query: { shipment_id: id, limit: 20 } }),
      api('/model/info'),
    ]);
    renderShipmentEvents(eventsRes);
    renderShipmentRisk(riskRes);
    state.modelInfo = modelRes.status === 'fulfilled' ? modelRes.value : null;
    renderShipmentPrediction(detail, state.modelInfo);
    renderShipmentAlerts(alertsRes);
  } catch (err) {
    errorState(summary, err, () => loadShipmentDetail(id));
  }
}

function renderShipmentSummary(detail) {
  const items = [
    ['Source order', esc(detail.source_order_id)],
    ['Shipping mode', esc(detail.shipping_mode || '—')],
    ['Current status', statusBadge(detail.current_status)],
    ['Delivery status', detail.delivery_status ? deliveryBadge(detail.delivery_status) : '—'],
    ['Scheduled days', detail.scheduled_days == null ? '—' : esc(detail.scheduled_days)],
    ['Actual days', detail.actual_days == null ? '—' : esc(detail.actual_days)],
    ['Shipped at', esc(fmtDate(detail.shipped_at))],
    ['Expected delivery', esc(fmtDate(detail.expected_delivery_at))],
    ['Actual delivery', esc(fmtDate(detail.actual_delivery_at))],
    ['Market', esc(detail.order.market || '—')],
    ['Region', esc(detail.order.order_region || '—')],
    ['Country', esc(detail.order.order_country || '—')],
    ['Order status', esc(detail.order.order_status || '—')],
    ['Data origin', badge(detail.data_origin, ORIGIN_TONE[detail.data_origin] || 'grey')],
  ];
  qs('shipment-summary').innerHTML = `<dl class="detail-list">${items.map(([label, value]) => `<div><dt>${esc(label)}</dt><dd>${value}</dd></div>`).join('')}</dl>`;
}

function renderShipmentRisk(result) {
  const host = qs('shipment-risk');
  if (!result || result.status !== 'fulfilled') {
    const reason = result && result.reason;
    if (reason && reason.status === 404) empty(host, 'No risk assessment', 'No rule-based risk index has been computed for this shipment.');
    else if (reason && reason.status) errorState(host, reason);
    else empty(host, 'No risk assessment', 'Run monitoring to generate a rule-based risk index.');
    return;
  }
  const a = result.value;
  const factors = a.factors || {};
  const list = Object.entries(factors).slice(0, 5).map(([name, value]) => `<li><span>${esc(pretty(name))}</span><span class="pts">${esc(value.points)}</span></li>`).join('');
  host.innerHTML = `
    <div class="kpi-card" style="box-shadow:none">
      <div class="kpi-label">Heuristic risk index</div>
      <div class="kpi-value ${a.category === 'high' || a.category === 'critical' ? 'risk' : ''}">${a.score == null ? '—' : esc(a.score)}</div>
      <div class="kpi-sub">${badge(a.category, RISK_TONE[a.category] || 'grey')} · completeness ${fmtPct(a.data_completeness)}</div>
    </div>
    <p class="panel-note" style="margin-top:12px">Version ${esc(a.model_version || '—')} · assessed ${esc(fmtDate(a.assessed_at))}</p>
    ${a.missing_inputs && a.missing_inputs.length ? `<p class="panel-note">Missing inputs: ${esc(a.missing_inputs.join(', '))}</p>` : ''}
    <ul class="risk-factors">${list}</ul>
    <p class="panel-note" style="margin-top:10px">A heuristic index, not a probability.</p>`;
}

function renderShipmentPrediction(detail, modelInfo) {
  const host = qs('shipment-prediction');
  const available = Boolean(modelInfo && modelInfo.available);
  host.innerHTML = `
    <div class="banner light"><div><strong>Prediction vs observed.</strong> The model estimates delay probability from order-time features only. Observed outcome (${esc(detail.delivery_status || 'pending')}) is shown separately.</div></div>
    <div class="toolbar" style="margin-top:14px">
      <button class="btn primary" id="run-prediction" type="button" ${available ? '' : 'disabled'}>Run delay prediction</button>
      <span class="panel-note">${available ? `Model ${esc(modelInfo.model_version || '')}` : 'Model artifact unavailable — rule-based monitoring still works.'}</span>
    </div>
    <div id="prediction-result"></div>`;
  const button = qs('run-prediction');
  if (!button) return;
  button.addEventListener('click', async () => {
    const out = qs('prediction-result');
    out.innerHTML = '<div class="skeleton rows"></div>';
    button.disabled = true;
    try {
      const p = await api('/predictions/delay', { method: 'POST', body: { shipment_id: detail.id } });
      out.innerHTML = renderPredictionResult(p);
    } catch (err) {
      errorState(out, err);
    } finally {
      button.disabled = false;
    }
  });
}

function renderPredictionResult(p) {
  const verdict = p.predicted_delay ? badge('predicted late', 'rose') : badge('predicted on time', 'teal');
  const observed = p.observed && p.observed.delivery_status
    ? `${esc(p.observed.delivery_status)}${p.observed.observed_is_late == null ? '' : ' · ' + (p.observed.observed_is_late ? 'late' : 'on time')}`
    : 'pending';
  return `<dl class="detail-list" style="margin-top:14px">
      <div><dt>Prediction</dt><dd>${verdict}</dd></div>
      <div><dt>Delay probability</dt><dd>${fmtPct(p.delay_probability)}</dd></div>
      <div><dt>Threshold</dt><dd>${esc(p.threshold)}</dd></div>
      <div><dt>Model version</dt><dd>${esc(p.model_version || '—')}</dd></div>
      <div><dt>Predicted at</dt><dd>${esc(fmtDate(p.prediction_time))}</dd></div>
      <div><dt>Observed outcome</dt><dd>${observed}</dd></div>
    </dl>
    <p class="panel-note">Model estimate — not an observed outcome. ${Object.keys(p.features_used || {}).length} pre-outcome features used.</p>`;
}

function renderShipmentEvents(result) {
  const host = qs('shipment-events');
  if (!result || result.status !== 'fulfilled') { errorState(host, result && result.reason); return; }
  const data = result.value;
  if (!data.items.length) {
    empty(host, 'No timeline events', 'Historical shipments have no event stream. Simulator/API events appear here.');
    return;
  }
  host.innerHTML = `<ul class="timeline">${data.items.map((event) => `
    <li class="timeline-item">
      <span class="timeline-dot"></span>
      <div class="timeline-head"><span class="timeline-title">${esc(pretty(event.event_type))}</span>${badge(event.source_type, event.source_type === 'simulator' ? 'amber' : 'blue')}</div>
      <div class="timeline-meta">Event ${esc(fmtDate(event.event_time))} · ingested ${esc(fmtDate(event.ingested_at))}</div>
      ${event.location_name ? `<div class="timeline-meta">${esc(event.location_name)}</div>` : ''}
    </li>`).join('')}</ul>`;
}

function renderShipmentAlerts(result) {
  const host = qs('shipment-alerts');
  if (!result || result.status !== 'fulfilled') {
    if (result && result.reason && result.reason.status === 404) empty(host, 'No alerts', 'No alerts reference this shipment.');
    else errorState(host, result && result.reason);
    return;
  }
  const data = result.value;
  if (!data.items.length) { empty(host, 'No alerts', 'No alerts reference this shipment.'); return; }
  host.innerHTML = `<table class="data"><thead><tr><th scope="col">Rule</th><th scope="col">Severity</th><th scope="col">Status</th><th scope="col">Detected</th></tr></thead><tbody>
    ${data.items.map((a) => `<tr><td>${esc(a.rule_id || a.alert_type)}</td><td>${badge(a.severity, SEVERITY_TONE[a.severity] || 'grey')}</td><td>${badge(a.status, a.status === 'open' ? 'rose' : a.status === 'acknowledged' ? 'amber' : 'teal')}</td><td>${esc(fmtDate(a.detected_at))}</td></tr>`).join('')}
  </tbody></table>`;
}

/* ----------------------------- risk page ----------------------------- */

async function loadRisk() {
  skeleton(qs('risk-model'), 2, 'rows');
  skeleton(qs('risk-kpis'), 4, 'kpi');
  skeleton(qs('risk-table'), 3, 'rows');
  qs('risk-model-banner').innerHTML = '';
  qs('risk-category').value = state.risk.category;
  try {
    const [model, risks, overview] = await Promise.all([
      api('/model/info'),
      api('/risks/latest', { query: { limit: state.risk.limit, offset: state.risk.offset, category: state.risk.category } }),
      api('/dashboard/overview'),
    ]);
    state.modelInfo = model;
    renderRiskModel(model);
    renderRiskKpis(overview, risks);
    renderRiskTable(risks);
  } catch (err) {
    errorState(qs('risk-table'), err, loadRisk);
  }
}

function renderRiskModel(model) {
  const host = qs('risk-model');
  const available = Boolean(model && model.available);
  if (!available) {
    qs('risk-model-banner').innerHTML = `<div class="banner warn"><div><strong>Delay prediction model unavailable.</strong> Add the artifact or run <code>python -m ml.training.train</code>. Rule-based risk and monitoring continue to work.</div></div>`;
  }
  const metrics = model && model.metrics ? model.metrics : null;
  const featureCount = model && Array.isArray(model.features) ? model.features.length : null;
  const pctMetric = (value) => (value == null || typeof value !== 'number' ? '—' : fmtPct(value));
  const decimalMetric = (value) => (value == null || typeof value !== 'number' ? '—' : Number(value).toFixed(4));
  const metricCards = [
    ['Precision', metrics ? pctMetric(metrics.precision) : '—'],
    ['Recall', metrics ? pctMetric(metrics.recall) : '—'],
    ['F1', metrics ? pctMetric(metrics.f1) : '—'],
    ['ROC-AUC', metrics ? pctMetric(metrics.roc_auc) : '—'],
    ['PR-AUC', metrics ? pctMetric(metrics.pr_auc) : '—'],
    ['Brier score', metrics ? decimalMetric(metrics.brier) : '—'],
  ];
  host.innerHTML = `
    <div class="panel-head model-head">
      <div><p class="eyebrow">Model</p><h2>Delay prediction model</h2></div>
      <div class="model-head-status">${badge(available ? 'available' : 'unavailable', available ? 'teal' : 'rose')}</div>
    </div>
    <dl class="model-meta">
      <div><dt>Version</dt><dd>${esc((model && model.model_version) || '—')}</dd></div>
      <div><dt>Trained</dt><dd>${esc(fmtDate(model && model.trained_at))}</dd></div>
      <div><dt>Prediction point</dt><dd>${esc((model && model.prediction_point) || '—')}</dd></div>
      <div><dt>Features</dt><dd>${featureCount == null ? '—' : fmtNum(featureCount)}</dd></div>
    </dl>
    <section class="model-target-block">
      <p class="eyebrow">Target definition</p>
      <p class="model-target-text">${esc((model && model.target) || '—')}</p>
    </section>
    <section class="model-eval-block">
      <div class="model-eval-head">
        <div><p class="eyebrow">Evaluation</p><h3>Held-out test metrics</h3></div>
        <span class="panel-note">${metrics && metrics.n != null ? `Held-out test split · n = ${fmtNum(metrics.n)}` : 'Held-out test split'}</span>
      </div>
      ${metrics
        ? `<div class="model-metric-grid">${metricCards.map(([label, value]) => `
            <div class="model-metric${label === 'Brier score' ? ' is-brier' : ''}">
              <span class="model-metric-label">${esc(label)}</span>
              <span class="model-metric-value">${esc(value)}</span>
            </div>`).join('')}</div>`
        : `<p class="panel-note">Held-out metrics are unavailable.</p>`}
    </section>
    ${model && model.limitations ? `<div class="model-limitations"><p class="eyebrow">Limitations</p><p class="panel-note">${esc(model.limitations)}</p></div>` : ''}`;
}

function renderRiskKpis(overview, risks) {
  const dist = overview.risk_distribution || [];
  const count = (label) => { const item = dist.find((d) => d.label === label); return item ? item.value : 0; };
  renderKpiCards(qs('risk-kpis'), [
    { label: 'Assessed shipments', value: fmtNum(risks.total), sub: 'Latest rule-based assessment per shipment', cardTone: 'risk-kpi-assessed' },
    { label: 'High + critical', value: fmtNum(count('high') + count('critical')), sub: 'Rule-based risk index', tone: 'risk', cardTone: 'risk-kpi-high' },
    { label: 'Critical', value: fmtNum(count('critical')), sub: 'Highest risk band', tone: 'alert', cardTone: 'risk-kpi-critical' },
    { label: 'Insufficient data', value: fmtNum(count('insufficient_data')), sub: 'Missing core prediction-time inputs', tone: 'neutral', cardTone: 'risk-kpi-insufficient' },
  ]);
}

function renderRiskTable(data) {
  const host = qs('risk-table');
  if (!data.items.length) {
    empty(host, 'No risk assessments', 'Run monitoring to generate the rule-based risk index.');
    qs('risk-pager').innerHTML = '';
    return;
  }
  host.innerHTML = `<table class="data risk-table">
      <caption class="visually-hidden">Latest rule-based risk assessment per shipment</caption>
      <thead><tr>
      <th scope="col">Shipment</th><th scope="col">Category</th><th scope="col" class="num">Index</th>
      <th scope="col" class="num">Completeness</th><th scope="col">Version</th><th scope="col">Assessed</th></tr></thead><tbody>
      ${data.items.map((r) => `<tr>
        <td class="cell-shipment"><a href="#shipment/${r.shipment_id}">#${r.shipment_id}</a></td>
        <td class="cell-category">${badge(r.category, RISK_TONE[r.category] || 'grey')}</td>
        <td class="num cell-index">${r.score == null ? '—' : esc(r.score)}</td>
        <td class="num cell-completeness">${fmtPct(r.data_completeness)}</td>
        <td class="cell-version">${esc(r.model_version || '—')}</td>
        <td class="cell-assessed">${esc(fmtDate(r.assessed_at))}</td>
      </tr>`).join('')}
    </tbody></table>`;
  renderPager('risk-pager', data,
    () => { state.risk.offset = Math.max(0, state.risk.offset - state.risk.limit); loadRisk(); },
    () => { state.risk.offset += state.risk.limit; loadRisk(); });
}

/* ----------------------------- alerts ----------------------------- */

function applyAlertFilters() {
  state.alerts.status = qs('alert-status').value;
  state.alerts.severity = qs('alert-severity').value;
  state.alerts.offset = 0;
  loadAlerts();
}

async function loadAlerts() {
  const host = qs('alerts-table');
  skeleton(host, 4, 'rows');
  qs('alert-status').value = state.alerts.status;
  qs('alert-severity').value = state.alerts.severity;
  try {
    const data = await api('/alerts', { query: { limit: state.alerts.limit, offset: state.alerts.offset, status: state.alerts.status, severity: state.alerts.severity } });
    renderAlertsTable(data);
    if (state.alerts.selected) loadAlertDetail(state.alerts.selected);
  } catch (err) {
    errorState(host, err, loadAlerts);
  }
}

function renderAlertsTable(data) {
  const host = qs('alerts-table');
  if (!data.items.length) {
    empty(host, 'No alerts', 'Alerts appear after monitoring detects an operational exception.');
    qs('alerts-pager').innerHTML = '';
    return;
  }
  host.innerHTML = `<table class="data"><thead><tr>
      <th scope="col">Rule</th><th scope="col">Severity</th><th scope="col">Status</th>
      <th scope="col">Shipment</th><th scope="col">Detected</th><th scope="col"></th></tr></thead><tbody>
      ${data.items.map((a) => `<tr class="${state.alerts.selected === a.id ? 'active' : ''}">
        <td>${esc(a.rule_id || a.alert_type)}</td>
        <td>${badge(a.severity, SEVERITY_TONE[a.severity] || 'grey')}</td>
        <td>${badge(a.status, a.status === 'open' ? 'rose' : a.status === 'acknowledged' ? 'amber' : 'teal')}</td>
        <td>${a.shipment_id ? `<a href="#shipment/${a.shipment_id}">#${a.shipment_id}</a>` : '—'}</td>
        <td>${esc(fmtDate(a.detected_at))}</td>
        <td><button class="btn ghost small" type="button" data-alert="${a.id}">Inspect</button></td>
      </tr>`).join('')}
    </tbody></table>`;
  host.querySelectorAll('[data-alert]').forEach((button) => {
    button.addEventListener('click', () => { state.alerts.selected = Number(button.dataset.alert); loadAlertDetail(state.alerts.selected); loadAlerts(); });
  });
  renderPager('alerts-pager', data,
    () => { state.alerts.offset = Math.max(0, state.alerts.offset - state.alerts.limit); loadAlerts(); },
    () => { state.alerts.offset += state.alerts.limit; loadAlerts(); });
}

async function loadAlertDetail(id) {
  const host = qs('alert-detail');
  skeleton(host, 2, 'rows');
  try {
    const alert = await api('/alerts/' + id);
    const evidence = alert.evidence ? JSON.stringify(alert.evidence, null, 2) : 'No evidence recorded.';
    const resolved = alert.status === 'resolved';
    host.innerHTML = `
      <div class="panel-head"><div><p class="eyebrow">Alert #${esc(alert.id)}</p><h2>${esc(alert.rule_id || alert.alert_type)}</h2></div>${badge(alert.severity, SEVERITY_TONE[alert.severity] || 'grey')}</div>
      <div class="timeline-head" style="margin-bottom:12px">${badge(alert.status, alert.status === 'open' ? 'rose' : alert.status === 'acknowledged' ? 'amber' : 'teal')} ${alert.shipment_id ? `<a href="#shipment/${alert.shipment_id}">Shipment #${esc(alert.shipment_id)}</a>` : ''}</div>
      <dl class="detail-list">
        <div><dt>Detected</dt><dd>${esc(fmtDate(alert.detected_at))}</dd></div>
        <div><dt>Acknowledged</dt><dd>${esc(fmtDate(alert.acknowledged_at))}</dd></div>
        <div><dt>Resolved</dt><dd>${esc(fmtDate(alert.resolved_at))}</dd></div>
        <div><dt>Resolution note</dt><dd>${esc(alert.resolution_note || '—')}</dd></div>
      </dl>
      <p class="eyebrow" style="margin-top:14px">Evidence</p>
      <pre class="evidence">${esc(evidence)}</pre>
      <div class="alert-actions">
        <button class="btn ghost small" id="alert-ack" type="button" ${alert.status === 'open' ? '' : 'disabled'}>Acknowledge</button>
        <label class="visually-hidden" for="alert-note">Resolution note</label>
        <textarea id="alert-note" class="note-input" rows="2" placeholder="Resolution note (required to resolve)" ${resolved ? 'disabled' : ''}>${esc(alert.resolution_note || '')}</textarea>
        <button class="btn primary small" id="alert-resolve" type="button" ${resolved ? 'disabled' : ''}>Resolve</button>
      </div>`;
    const ack = qs('alert-ack');
    ack.addEventListener('click', async () => {
      ack.disabled = true;
      try {
        await api('/alerts/' + alert.id, { method: 'PATCH', body: { action: 'acknowledge' } });
        toast('Alert acknowledged.', 'ok');
        loadAlertDetail(alert.id);
        loadAlerts();
      } catch (err) { toast(err.message, 'error'); ack.disabled = false; }
    });
    const resolve = qs('alert-resolve');
    resolve.addEventListener('click', async () => {
      const note = qs('alert-note').value.trim();
      if (!note) { toast('A resolution note is required.', 'error'); return; }
      resolve.disabled = true;
      try {
        await api('/alerts/' + alert.id, { method: 'PATCH', body: { action: 'resolve', resolution_note: note } });
        toast('Alert resolved.', 'ok');
        loadAlertDetail(alert.id);
        loadAlerts();
      } catch (err) { toast(err.message, 'error'); resolve.disabled = false; }
    });
  } catch (err) {
    errorState(host, err, () => loadAlertDetail(id));
  }
}

/* ----------------------------- data health ----------------------------- */

async function loadDataHealth() {
  skeleton(qs('health-kpis'), 6, 'kpi');
  skeleton(qs('health-runs'), 3, 'rows');
  skeleton(qs('health-provenance'), 3, 'rows');
  skeleton(qs('health-model'), 2, 'rows');
  qs('health-banner').innerHTML = '';
  try {
    const data = await api('/dashboard/data-health');
    state.modelInfo = data.model;
    const fresh = data.data_freshness || {};
    if (fresh.stale) banner(qs('health-banner'), 'warn', 'Historical snapshot.', fresh.note || '');
    else banner(qs('health-banner'), '', 'Data freshness.', fresh.note || '');

    renderKpiCards(qs('health-kpis'), [
      { label: 'Historical shipments', value: fmtNum(data.counts_by_origin.historical || 0), sub: 'Data origin: historical' },
      { label: 'Simulated shipments', value: fmtNum(data.counts_by_origin.simulated || 0), sub: 'Labelled demo fixtures', tone: 'risk' },
      { label: 'Shipment events', value: fmtNum(data.shipment_events), sub: 'Append-only event history' },
      { label: 'Weather observations', value: fmtNum(data.weather_observations), sub: 'External API data' },
      { label: 'Risk assessments', value: fmtNum(data.risk_assessments), sub: 'Append-only assessments' },
      { label: 'Active alerts', value: fmtNum(data.active_alerts), sub: 'Open or acknowledged', tone: 'alert' },
    ]);

    const runs = data.ingestion_runs || [];
    if (!runs.length) {
      empty(qs('health-runs'), 'No ingestion runs', 'Run the ingestion pipeline to populate data health.');
    } else {
      qs('health-runs').innerHTML = `<table class="data">
        <caption class="visually-hidden">Ingestion runs</caption>
        <colgroup><col><col><col><col><col><col><col><col></colgroup>
        <thead><tr>
        <th scope="col">Run</th><th scope="col">Source</th><th scope="col">Status</th>
        <th scope="col" class="num">Read</th><th scope="col" class="num">Inserted</th>
        <th scope="col" class="num">Failed rows</th><th scope="col" class="num">Failed checks</th><th scope="col">Started</th></tr></thead><tbody>
        ${runs.map((run) => `<tr>
          <td>#${esc(run.id)}</td><td>${esc(run.source_name)}</td>
          <td>${badge(run.status, run.status === 'completed' ? 'teal' : run.status === 'failed' ? 'rose' : 'blue')}</td>
          <td class="num">${fmtNum(run.rows_read)}</td><td class="num">${fmtNum(run.rows_inserted)}</td>
          <td class="num">${fmtNum(run.rows_failed)}</td><td class="num">${fmtNum(run.failed_checks)}</td>
          <td class="cell-started">${esc(fmtDate(run.started_at))}</td>
        </tr>`).join('')}
      </tbody></table>`;
    }

    const origins = Object.entries(data.counts_by_origin || {});
    qs('health-provenance').innerHTML = `
      <ul class="donut-legend" style="min-width:0">
        ${origins.map(([label, value]) => `<li><span class="swatch" style="background:${label === 'simulated' ? '#f6c177' : '#6d9bff'}"></span><span>${esc(label)}</span><span class="val">${fmtNum(value)}</span></li>`).join('') || '<li>No data</li>'}
      </ul>
      <p class="panel-note" style="margin-top:14px">Historical = observed DataCo records. Simulated = labelled fixtures. Weather = external API context. Predictions are model estimates.</p>
      <dl class="detail-list" style="margin-top:14px">
        <div><dt>Last ingestion</dt><dd>${esc(fmtDate(fresh.last_ingestion_at))}</dd></div>
        <div><dt>Last event</dt><dd>${esc(fmtDate(fresh.last_event_ingested_at))}</dd></div>
        <div><dt>Last risk</dt><dd>${esc(fmtDate(fresh.last_risk_assessed_at))}</dd></div>
      </dl>`;

    const model = data.model || {};
    qs('health-model').innerHTML = `
      <div class="timeline-head" style="margin-bottom:12px">${badge(model.available ? 'available' : 'unavailable', model.available ? 'teal' : 'rose')} <span class="panel-note">Version ${esc(model.model_version || '—')}</span></div>
      <dl class="detail-list">
        <div><dt>Trained</dt><dd>${esc(fmtDate(model.trained_at))}</dd></div>
        <div><dt>Prediction point</dt><dd>${esc(model.prediction_point || '—')}</dd></div>
        <div><dt>Features</dt><dd>${fmtNum((model.features && model.features.length) || 0)}</dd></div>
      </dl>
      ${model.limitations ? `<p class="panel-note" style="margin-top:12px">${esc(model.limitations)}</p>` : ''}`;
  } catch (err) {
    errorState(qs('health-kpis'), err, loadDataHealth);
  }
}

/* ----------------------------- methodology ----------------------------- */

function loadMethodology() {
  const definitions = [
    ['Total shipments', 'All tracked shipments across historical and simulated origins.'],
    ['Historical delivered', 'Shipments with data_origin = historical and a valid delivery outcome (Late delivery, Shipping on time, Advance shipping).'],
    ['On-time delivery rate', 'Delivered on-time shipments ÷ historical delivered shipments. On-time = Shipping on time or Advance shipping (delivered on or before the scheduled outcome).'],
    ['Late shipment rate', 'Late deliveries ÷ historical delivered shipments.'],
    ['Average delay (late)', 'Mean positive (actual_days − scheduled_days) for late deliveries.'],
    ['Active shipments', 'Shipments whose derived status is not delivered or canceled.'],
    ['High-risk shipments', 'Operational shipments whose latest rule-based risk index is high or critical.'],
    ['Open alerts', 'Alerts with status open or acknowledged.'],
    ['Heuristic risk index', 'Deterministic 0–100 rule-based index (method=rule, rules-v1). It is not a probability or a calibrated confidence.'],
    ['Predicted delay', 'Model estimate produced from order-time features only; displayed separately from observed outcomes.'],
  ];
  qs('method-definitions').innerHTML = definitions.map(([term, text]) => `<dl class="def-item"><dt>${esc(term)}</dt><dd>${esc(text)}</dd></dl>`).join('');

  qs('method-limits').innerHTML = `
    <p>The public DataCo dataset covers 2015–2018 for a single synthetic/anonymised operation; results do not generalise to a real company.</p>
    <p>No supplier, warehouse, inventory or true GPS/carrier data exists, so those features are intentionally absent. Simulated events and fixtures are labelled and are never presented as live tracking.</p>
    <p>Risk scores are heuristic indices, not probabilities. Delay-model probabilities may be uncalibrated; held-out metrics and calibration data are recorded with the model metadata.</p>
    <p>Weather is contextual external data and is not treated as proof of delay or mapped to shipments without a defensible location.</p>`;

  skeleton(qs('method-model'), 2, 'rows');
  api('/model/info').then((model) => {
    state.modelInfo = model;
    const metrics = model && model.metrics ? [
      ['Precision', model.metrics.precision], ['Recall', model.metrics.recall], ['F1', model.metrics.f1],
      ['ROC-AUC', model.metrics.roc_auc], ['PR-AUC', model.metrics.pr_auc], ['Brier', model.metrics.brier],
    ] : [];
    qs('method-model').innerHTML = `
      <div class="timeline-head" style="margin-bottom:10px">${badge(model.available ? 'available' : 'unavailable', model.available ? 'teal' : 'rose')} <span class="panel-note">${esc(model.model_version || '—')}</span></div>
      <p class="panel-note">Prediction point: ${esc(model.prediction_point || '—')}.</p>
      ${model.target ? `<p class="panel-note">${esc(model.target)}</p>` : ''}
      ${metrics.length ? `<div class="detail-list" style="margin-top:12px">${metrics.map(([label, value]) => `<div><dt>${esc(label)} · held-out</dt><dd>${value == null ? '—' : esc(typeof value === 'number' ? value.toFixed(4) : value)}</dd></div>`).join('')}</div>` : ''}
      ${model.limitations ? `<p class="panel-note" style="margin-top:12px">${esc(model.limitations)}</p>` : ''}`;
  }).catch((err) => errorState(qs('method-model'), err));
}

/* ----------------------------- routing ----------------------------- */

const ROUTES = new Set(['overview', 'shipments', 'risk', 'alerts', 'data-health', 'methodology']);

function currentRoute() {
  const raw = window.location.hash.replace(/^#\/?/, '');
  if (raw.startsWith('shipment/')) return { page: 'shipment', id: Number(raw.split('/')[1]) };
  return { page: ROUTES.has(raw) ? raw : 'overview' };
}

function closeNav() {
  document.body.classList.remove('nav-open');
  qs('backdrop').hidden = true;
  qs('menu-toggle').setAttribute('aria-expanded', 'false');
}

function renderRoute() {
  const route = currentRoute();
  document.querySelectorAll('.page').forEach((section) => { section.hidden = section.id !== 'page-' + route.page; });
  document.querySelectorAll('.nav-link').forEach((link) => {
    const active = link.dataset.page === route.page || (route.page === 'shipment' && link.dataset.page === 'shipments');
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  const section = qs('page-' + route.page);
  qs('pageTitle').textContent = section ? section.dataset.title : 'Overview';
  closeNav();
  window.scrollTo({ top: 0, behavior: 'auto' });

  if (route.page === 'shipment') {
    if (!route.id || Number.isNaN(route.id)) { window.location.hash = '#shipments'; return; }
    loadShipmentDetail(route.id);
    return;
  }
  if (route.page === 'overview') loadOverview();
  if (route.page === 'shipments') loadShipments();
  if (route.page === 'risk') loadRisk();
  if (route.page === 'alerts') loadAlerts();
  if (route.page === 'data-health') loadDataHealth();
  if (route.page === 'methodology') loadMethodology();
}

/* ----------------------------- init ----------------------------- */

function bindEvents() {
  qs('menu-toggle').addEventListener('click', () => {
    const open = document.body.classList.toggle('nav-open');
    qs('backdrop').hidden = !open;
    qs('menu-toggle').setAttribute('aria-expanded', String(open));
  });
  qs('backdrop').addEventListener('click', closeNav);
  qs('refreshBtn').addEventListener('click', () => renderRoute());
  qs('shipment-back').addEventListener('click', () => { window.location.hash = '#shipments'; });

  qs('ship-apply').addEventListener('click', applyShipmentFilters);
  qs('ship-q').addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); applyShipmentFilters(); } });
  qs('ship-size').addEventListener('change', applyShipmentFilters);
  qs('ship-reset').addEventListener('click', () => {
    qs('ship-q').value = '';
    qs('ship-status').value = '';
    qs('ship-delivery').value = '';
    qs('ship-size').value = '25';
    state.shipments = { q: '', status: '', delivery: '', limit: 25, offset: 0, sort: 'id', order: 'asc' };
    loadShipments();
  });

  qs('alert-apply').addEventListener('click', applyAlertFilters);
  qs('alert-reset').addEventListener('click', () => {
    qs('alert-status').value = '';
    qs('alert-severity').value = '';
    state.alerts.status = '';
    state.alerts.severity = '';
    state.alerts.offset = 0;
    loadAlerts();
  });

  qs('risk-category').addEventListener('change', () => {
    state.risk.category = qs('risk-category').value;
    state.risk.offset = 0;
    loadRisk();
  });

  window.addEventListener('hashchange', renderRoute);
  window.addEventListener('scroll', hideTip, { passive: true });
  window.addEventListener('resize', () => { hideTip(); if (window.innerWidth > 1080) closeNav(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') { hideTip(); closeNav(); } });

  qs('footVersion').textContent = 'Phase 6 · Control Tower';
}

document.addEventListener('DOMContentLoaded', () => {
  bindEvents();
  if (!window.location.hash) window.location.hash = '#overview';
  else renderRoute();
});

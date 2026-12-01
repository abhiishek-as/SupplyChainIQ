"""Dashboard aggregation service (Phase 6).

All KPI calculations read the Phase 6 SQL reporting views so the backend and
Power BI share one definition. Historical observed delivery KPIs use
``data_origin = 'historical'`` and valid delivery outcomes; operational
signals (risk, alerts) include simulated fixtures and are labelled as such.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.dashboard import (
    DataHealthResponse,
    DistributionItem,
    IngestionRunRead,
    OverviewKpis,
    OverviewResponse,
    RecentCriticalShipment,
    RegionRow,
    TrendPoint,
)
from app.services import prediction as prediction_service

DATA_MODE = "Historical DataCo dataset (2015–2018) + labelled simulated operational fixtures"
STALE_AFTER = timedelta(days=7)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _rows(session: Session, sql: str, params: dict | None = None) -> list[dict]:
    return [dict(row) for row in session.execute(text(sql), params or {}).mappings().all()]


def _one(session: Session, sql: str, params: dict | None = None) -> dict:
    rows = _rows(session, sql, params)
    return rows[0] if rows else {}


def _rate(numerator, denominator) -> float | None:
    if not denominator:
        return None
    return round(float(numerator) / float(denominator), 4)


def _ingestion_row(row: dict) -> IngestionRunRead:
    return IngestionRunRead(
        id=int(row["ingestion_run_id"]),
        source_name=row["source_name"],
        status=row["status"],
        started_at=row.get("started_at"),
        finished_at=row.get("finished_at"),
        rows_read=int(row.get("rows_read") or 0),
        rows_inserted=int(row.get("rows_inserted") or 0),
        rows_failed=int(row.get("rows_failed") or 0),
        failed_checks=int(row.get("failed_checks") or 0),
    )


def overview(session: Session, *, now: datetime | None = None, trend_months: int = 12) -> OverviewResponse:
    now = now or _now()

    totals = _one(
        session,
        """
        SELECT
            count(*) AS total_shipments,
            count(*) FILTER (WHERE data_origin = 'historical') AS historical_shipments,
            count(*) FILTER (WHERE data_origin = 'simulated') AS simulated_shipments,
            count(*) FILTER (WHERE data_origin = 'historical' AND is_valid_outcome) AS historical_delivered,
            count(*) FILTER (WHERE data_origin = 'historical' AND is_on_time) AS on_time_shipments,
            count(*) FILTER (WHERE data_origin = 'historical' AND is_late) AS late_shipments,
            count(*) FILTER (WHERE is_canceled) AS canceled_shipments,
            count(*) FILTER (WHERE current_status NOT IN ('delivered', 'canceled')) AS active_shipments
        FROM vw_shipment_overview
        """,
    )
    delivered = int(totals.get("historical_delivered") or 0)
    on_time = int(totals.get("on_time_shipments") or 0)
    late = int(totals.get("late_shipments") or 0)

    risk_rows = _rows(
        session,
        "SELECT COALESCE(risk_category, 'unknown') AS label, count(*) AS value "
        "FROM vw_risk_assessment_latest GROUP BY 1 ORDER BY 2 DESC",
    )
    risk_distribution = [DistributionItem(label=r["label"], value=int(r["value"])) for r in risk_rows]
    high_risk = sum(item.value for item in risk_distribution if item.label in ("high", "critical"))

    open_alerts = int(
        _one(session, "SELECT count(*) AS n FROM vw_active_alerts").get("n") or 0
    )
    alert_rows = _rows(
        session,
        "SELECT severity AS label, count(*) AS value FROM vw_active_alerts "
        "GROUP BY 1 ORDER BY 2 DESC",
    )
    alerts_by_severity = [
        DistributionItem(label=r["label"], value=int(r["value"])) for r in alert_rows
    ]

    status_rows = _rows(
        session,
        "SELECT COALESCE(delivery_status, 'unknown') AS label, count(*) AS value "
        "FROM vw_shipment_overview WHERE data_origin = 'historical' "
        "GROUP BY 1 ORDER BY 2 DESC",
    )
    delivery_status_distribution = [
        DistributionItem(label=r["label"], value=int(r["value"])) for r in status_rows
    ]

    trend_rows = _rows(
        session,
        """
        SELECT to_char(month, 'YYYY-MM') AS month,
               delivered_shipments AS shipments,
               on_time_rate,
               late_rate,
               avg_delay_days_delivered_late AS avg_delay_days
        FROM vw_delivery_performance
        ORDER BY month DESC
        LIMIT :limit
        """,
        {"limit": trend_months},
    )
    trend_rows.reverse()
    volume_trend = [
        TrendPoint(
            month=r["month"],
            shipments=int(r["shipments"] or 0),
            on_time_rate=float(r["on_time_rate"]) if r.get("on_time_rate") is not None else None,
            late_rate=float(r["late_rate"]) if r.get("late_rate") is not None else None,
            avg_delay_days=float(r["avg_delay_days"]) if r.get("avg_delay_days") is not None else None,
        )
        for r in trend_rows
    ]

    region_rows = _rows(
        session,
        """
        SELECT order_region AS region, shipments, late_shipments, on_time_rate, avg_delay_days
        FROM vw_region_performance
        WHERE order_region IS NOT NULL AND shipments > 0
        ORDER BY shipments DESC
        LIMIT 8
        """,
    )
    regions = [
        RegionRow(
            region=r["region"],
            shipments=int(r["shipments"] or 0),
            late_shipments=int(r["late_shipments"] or 0),
            on_time_rate=float(r["on_time_rate"]) if r.get("on_time_rate") is not None else None,
            avg_delay_days=float(r["avg_delay_days"]) if r.get("avg_delay_days") is not None else None,
        )
        for r in region_rows
    ]

    recent_rows = _rows(
        session,
        """
        SELECT shipment_id, source_order_id, order_region, order_country, current_status,
               delivery_status, risk_category, risk_score, assessed_at, data_origin
        FROM vw_risk_assessment_latest
        WHERE risk_category IN ('high', 'critical')
        ORDER BY assessed_at DESC NULLS LAST
        LIMIT 6
        """,
    )
    recent_critical = [
        RecentCriticalShipment(
            shipment_id=int(r["shipment_id"]),
            source_order_id=r.get("source_order_id"),
            order_region=r.get("order_region"),
            order_country=r.get("order_country"),
            current_status=r.get("current_status"),
            delivery_status=r.get("delivery_status"),
            risk_category=r.get("risk_category"),
            risk_score=float(r["risk_score"]) if r.get("risk_score") is not None else None,
            assessed_at=r.get("assessed_at"),
            data_origin=r.get("data_origin"),
        )
        for r in recent_rows
    ]

    kpis = OverviewKpis(
        total_shipments=int(totals.get("total_shipments") or 0),
        historical_shipments=int(totals.get("historical_shipments") or 0),
        simulated_shipments=int(totals.get("simulated_shipments") or 0),
        historical_delivered=delivered,
        on_time_rate=_rate(on_time, delivered),
        late_rate=_rate(late, delivered),
        late_shipments=late,
        canceled_shipments=int(totals.get("canceled_shipments") or 0),
        active_shipments=int(totals.get("active_shipments") or 0),
        high_risk_shipments=high_risk,
        open_alerts=open_alerts,
    )

    return OverviewResponse(
        generated_at=now,
        data_mode=DATA_MODE,
        kpis=kpis,
        volume_trend=volume_trend,
        delivery_status_distribution=delivery_status_distribution,
        risk_distribution=risk_distribution,
        alerts_by_severity=alerts_by_severity,
        regions=regions,
        recent_critical=recent_critical,
    )


def data_health(session: Session, *, now: datetime | None = None) -> DataHealthResponse:
    now = now or _now()

    origin_rows = _rows(
        session,
        "SELECT data_origin AS label, count(*) AS value FROM vw_shipment_overview GROUP BY 1",
    )
    counts_by_origin = {r["label"] or "unknown": int(r["value"]) for r in origin_rows}

    ingestion_rows = _rows(
        session,
        "SELECT * FROM vw_data_health ORDER BY ingestion_run_id DESC LIMIT 10",
    )
    ingestion_runs = [_ingestion_row(r) for r in ingestion_rows]
    latest = ingestion_runs[0] if ingestion_runs else None

    shipment_events = int(
        _one(session, "SELECT count(*) AS n FROM shipment_events").get("n") or 0
    )
    weather = int(
        _one(session, "SELECT count(*) AS n FROM weather_observations").get("n") or 0
    )
    active_alerts = int(
        _one(session, "SELECT count(*) AS n FROM vw_active_alerts").get("n") or 0
    )
    risk_count = int(
        _one(session, "SELECT count(*) AS n FROM risk_assessments").get("n") or 0
    )

    last_event = _one(
        session, "SELECT max(ingested_at) AS last_event_at FROM shipment_events"
    ).get("last_event_at")
    last_risk = _one(
        session, "SELECT max(assessed_at) AS last_risk_at FROM risk_assessments"
    ).get("last_risk_at")
    last_ingestion_at = latest.finished_at or latest.started_at if latest else None

    stale = True
    freshness_note = "No ingestion has been recorded yet."
    if last_ingestion_at is not None:
        stale = (now - last_ingestion_at) > STALE_AFTER
        freshness_note = (
            "Latest ingestion is older than 7 days; this is a historical snapshot, not a live feed."
            if stale
            else "Recent ingestion recorded."
        )

    return DataHealthResponse(
        generated_at=now,
        counts_by_origin=counts_by_origin,
        latest_ingestion=latest,
        ingestion_runs=ingestion_runs,
        shipment_events=shipment_events,
        weather_observations=weather,
        active_alerts=active_alerts,
        risk_assessments=risk_count,
        model=prediction_service.model_info(),
        data_freshness={
            "last_ingestion_at": last_ingestion_at.isoformat() if last_ingestion_at else None,
            "last_event_ingested_at": last_event.isoformat() if last_event else None,
            "last_risk_assessed_at": last_risk.isoformat() if last_risk else None,
            "stale": stale,
            "note": freshness_note,
        },
    )

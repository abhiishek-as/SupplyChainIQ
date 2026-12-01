"""phase6 reporting views

Revision ID: c6d1e2f3a4b5
Revises: 398f9defa2da
Create Date: 2026-12-01

Creates read-only SQL reporting views shared by the dashboard API and Power BI.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "c6d1e2f3a4b5"
down_revision: str | None = "398f9defa2da"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VIEWS = {
    "vw_shipment_overview": """
        CREATE VIEW vw_shipment_overview AS
        SELECT
            s.id AS shipment_id,
            s.order_id,
            o.source_order_id,
            o.order_datetime,
            o.shipping_mode,
            o.market,
            o.order_region,
            o.order_country,
            o.order_state,
            o.order_status,
            s.scheduled_days,
            s.actual_days,
            s.shipped_at,
            s.expected_delivery_at,
            s.actual_delivery_at,
            s.delivery_status,
            s.current_status,
            s.data_origin,
            (s.delivery_status IN ('Late delivery', 'Shipping on time', 'Advance shipping')) AS is_valid_outcome,
            (s.delivery_status = 'Shipping canceled' OR o.order_status = 'CANCELED') AS is_canceled,
            (s.delivery_status = 'Late delivery') AS is_late,
            (s.delivery_status IN ('Shipping on time', 'Advance shipping')) AS is_on_time,
            CASE
                WHEN s.delivery_status IN ('Late delivery', 'Shipping on time', 'Advance shipping')
                THEN GREATEST(COALESCE(s.actual_days, 0) - COALESCE(s.scheduled_days, 0), 0)
                ELSE NULL
            END AS delay_days
        FROM shipments s
        JOIN orders o ON o.id = s.order_id
    """,
    "vw_delivery_performance": """
        CREATE VIEW vw_delivery_performance AS
        SELECT
            date_trunc('month', order_datetime) AS month,
            count(*) FILTER (WHERE is_valid_outcome) AS delivered_shipments,
            count(*) FILTER (WHERE is_late) AS late_shipments,
            count(*) FILTER (WHERE is_on_time) AS on_time_shipments,
            count(*) FILTER (WHERE is_canceled) AS canceled_shipments,
            round(
                (count(*) FILTER (WHERE is_on_time))::numeric
                / NULLIF(count(*) FILTER (WHERE is_valid_outcome), 0), 4
            ) AS on_time_rate,
            round(
                (count(*) FILTER (WHERE is_late))::numeric
                / NULLIF(count(*) FILTER (WHERE is_valid_outcome), 0), 4
            ) AS late_rate,
            round(avg(delay_days) FILTER (WHERE is_late), 3) AS avg_delay_days_delivered_late
        FROM vw_shipment_overview
        WHERE data_origin = 'historical'
        GROUP BY 1
    """,
    "vw_region_performance": """
        CREATE VIEW vw_region_performance AS
        SELECT
            order_region,
            count(*) FILTER (WHERE is_valid_outcome) AS shipments,
            count(*) FILTER (WHERE is_late) AS late_shipments,
            round(
                (count(*) FILTER (WHERE is_on_time))::numeric
                / NULLIF(count(*) FILTER (WHERE is_valid_outcome), 0), 4
            ) AS on_time_rate,
            round(avg(delay_days) FILTER (WHERE is_late), 3) AS avg_delay_days
        FROM vw_shipment_overview
        WHERE data_origin = 'historical' AND is_valid_outcome
        GROUP BY order_region
    """,
    "vw_risk_assessment_latest": """
        CREATE VIEW vw_risk_assessment_latest AS
        SELECT DISTINCT ON (r.shipment_id)
            r.id AS assessment_id,
            r.shipment_id,
            r.score AS risk_score,
            r.category AS risk_category,
            r.method,
            r.model_version,
            r.assessed_at,
            s.current_status,
            s.delivery_status,
            s.data_origin,
            o.source_order_id,
            o.order_region,
            o.order_country,
            o.order_datetime
        FROM risk_assessments r
        JOIN shipments s ON s.id = r.shipment_id
        JOIN orders o ON o.id = s.order_id
        WHERE r.shipment_id IS NOT NULL AND r.method = 'rule'
        ORDER BY r.shipment_id, r.assessed_at DESC, r.id DESC
    """,
    "vw_active_alerts": """
        CREATE VIEW vw_active_alerts AS
        SELECT
            a.id AS alert_id,
            a.alert_type,
            a.severity,
            a.status,
            a.rule_id,
            a.shipment_id,
            a.entity_type,
            a.entity_id,
            a.detected_at,
            a.acknowledged_at,
            a.resolved_at,
            a.resolution_note,
            s.source_shipment_key,
            s.current_status,
            s.delivery_status,
            s.data_origin,
            o.source_order_id,
            o.order_region,
            o.order_country
        FROM alerts a
        LEFT JOIN shipments s ON s.id = a.shipment_id
        LEFT JOIN orders o ON o.id = s.order_id
        WHERE a.status IN ('open', 'acknowledged')
    """,
    "vw_data_health": """
        CREATE VIEW vw_data_health AS
        SELECT
            r.id AS ingestion_run_id,
            r.source_name,
            r.source_file,
            r.status,
            r.started_at,
            r.finished_at,
            r.rows_read,
            r.rows_inserted,
            r.rows_skipped,
            r.rows_failed,
            r.error_summary,
            count(q.id) AS quality_checks,
            count(q.id) FILTER (WHERE q.passed = false) AS failed_checks,
            count(q.id) FILTER (WHERE q.passed = false AND q.severity = 'error') AS error_checks
        FROM ingestion_runs r
        LEFT JOIN data_quality_results q ON q.ingestion_run_id = r.id
        GROUP BY
            r.id, r.source_name, r.source_file, r.status, r.started_at, r.finished_at,
            r.rows_read, r.rows_inserted, r.rows_skipped, r.rows_failed, r.error_summary
    """,
}


def upgrade() -> None:
    for view_name, statement in VIEWS.items():
        op.execute(statement)


def downgrade() -> None:
    for view_name in reversed(list(VIEWS)):
        op.execute(f"DROP VIEW IF EXISTS {view_name}")

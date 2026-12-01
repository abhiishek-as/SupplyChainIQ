"""Schemas for dashboard/reporting endpoints (Phase 6)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class OverviewKpis(BaseModel):
    total_shipments: int
    historical_shipments: int
    simulated_shipments: int
    historical_delivered: int
    on_time_rate: float | None = None
    late_rate: float | None = None
    late_shipments: int
    canceled_shipments: int
    active_shipments: int
    high_risk_shipments: int
    open_alerts: int


class TrendPoint(BaseModel):
    month: str
    shipments: int
    on_time_rate: float | None = None
    late_rate: float | None = None
    avg_delay_days: float | None = None


class DistributionItem(BaseModel):
    label: str
    value: int


class RegionRow(BaseModel):
    region: str | None = None
    shipments: int
    late_shipments: int
    on_time_rate: float | None = None
    avg_delay_days: float | None = None


class RecentCriticalShipment(BaseModel):
    shipment_id: int
    source_order_id: int | None = None
    order_region: str | None = None
    order_country: str | None = None
    current_status: str | None = None
    delivery_status: str | None = None
    risk_category: str | None = None
    risk_score: float | None = None
    assessed_at: datetime | None = None
    data_origin: str | None = None


class OverviewResponse(BaseModel):
    generated_at: datetime
    data_mode: str
    kpis: OverviewKpis
    volume_trend: list[TrendPoint]
    delivery_status_distribution: list[DistributionItem]
    risk_distribution: list[DistributionItem]
    alerts_by_severity: list[DistributionItem]
    regions: list[RegionRow]
    recent_critical: list[RecentCriticalShipment]


class IngestionRunRead(BaseModel):
    id: int
    source_name: str
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    rows_read: int
    rows_inserted: int
    rows_failed: int
    failed_checks: int


class DataHealthResponse(BaseModel):
    generated_at: datetime
    counts_by_origin: dict[str, int]
    latest_ingestion: IngestionRunRead | None = None
    ingestion_runs: list[IngestionRunRead]
    shipment_events: int
    weather_observations: int
    active_alerts: int
    risk_assessments: int
    model: dict
    data_freshness: dict

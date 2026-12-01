"""SQLAlchemy ORM models for SupplyChainIQ (Phase 2).

Design notes
------------
* One DataCo CSV row is an order *line item* (``Order Item Id``). ``orders`` is
  the parent and ``order_items`` holds the lines.
* An order can have zero or more ``shipments``; we never assume 1:1.
* ``shipment_events`` is an append-only history with a unique ``event_id`` for
  idempotent ingestion, and stores ``event_time`` separately from
  ``ingested_at``.
* ``suppliers``, ``warehouses`` and ``inventory_records`` are intentionally
  empty, generic scaffolds: the DataCo dataset has no supplier/warehouse/
  inventory data, so no rows may be fabricated here.
* Provenance is tracked with ``data_origin`` / ``source_type`` so historical,
  simulated, external and predicted data can be distinguished.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import (
    AlertSeverity,
    AlertStatus,
    DataOrigin,
    DataQualitySeverity,
    EventSourceType,
    EventType,
    IngestionStatus,
    RiskEntityType,
    RiskMethod,
    ShipmentStatus,
    WeatherKind,
    enum_type,
)


class TimestampMixin:
    """Adds UTC ``created_at`` / ``updated_at`` columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("source_system", "source_customer_id", name="uq_customers_source"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="dataco")
    source_customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    segment: Mapped[str | None] = mapped_column(String(50))
    city: Mapped[str | None] = mapped_column(String(255))
    state: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(100))

    orders: Mapped[list[Order]] = relationship(back_populates="customer")


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("source_system", "source_product_id", name="uq_products_source"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="dataco")
    source_product_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    category_source_id: Mapped[int | None] = mapped_column(BigInteger)
    category_name: Mapped[str | None] = mapped_column(String(255))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    image_url: Mapped[str | None] = mapped_column(String(500))

    order_items: Mapped[list[OrderItem]] = relationship(back_populates="product")


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("source_system", "source_order_id", name="uq_orders_source"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="dataco")
    source_order_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))

    order_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    order_status: Mapped[str | None] = mapped_column(String(40))
    payment_type: Mapped[str | None] = mapped_column(String(40))
    shipping_mode: Mapped[str | None] = mapped_column(String(60))
    market: Mapped[str | None] = mapped_column(String(60))
    order_region: Mapped[str | None] = mapped_column(String(120))
    order_country: Mapped[str | None] = mapped_column(String(120))
    order_state: Mapped[str | None] = mapped_column(String(120))
    order_city: Mapped[str | None] = mapped_column(String(255))
    data_origin: Mapped[DataOrigin] = mapped_column(
        enum_type(DataOrigin), nullable=False, default=DataOrigin.HISTORICAL
    )

    customer: Mapped[Customer | None] = relationship(back_populates="orders")
    items: Mapped[list[OrderItem]] = relationship(back_populates="order")
    shipments: Mapped[list[Shipment]] = relationship(back_populates="order")


class OrderItem(TimestampMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint(
            "source_system", "source_order_item_id", name="uq_order_items_source"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))

    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="dataco")
    source_order_item_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quantity: Mapped[int | None] = mapped_column(Integer)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    discount_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    profit_ratio: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    item_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    sales: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship(back_populates="order_items")


class Shipment(TimestampMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint(
            "source_system", "source_shipment_key", name="uq_shipments_source"
        ),
        Index("ix_shipments_order_id", "order_id"),
        Index("ix_shipments_current_status", "current_status"),
        Index("ix_shipments_expected_delivery_at", "expected_delivery_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)

    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="dataco")
    source_shipment_key: Mapped[str] = mapped_column(String(120), nullable=False)
    shipping_mode: Mapped[str | None] = mapped_column(String(60))

    scheduled_days: Mapped[int | None] = mapped_column(Integer)
    actual_days: Mapped[int | None] = mapped_column(Integer)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivery_status: Mapped[str | None] = mapped_column(String(40))

    current_status: Mapped[ShipmentStatus] = mapped_column(
        enum_type(ShipmentStatus), nullable=False, default=ShipmentStatus.UNKNOWN
    )
    data_origin: Mapped[DataOrigin] = mapped_column(
        enum_type(DataOrigin), nullable=False, default=DataOrigin.HISTORICAL
    )

    order: Mapped[Order] = relationship(back_populates="shipments")
    events: Mapped[list[ShipmentEvent]] = relationship(back_populates="shipment")


class ShipmentEvent(Base):
    __tablename__ = "shipment_events"
    __table_args__ = (
        Index("ix_shipment_events_shipment_time", "shipment_id", "event_time"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id"), nullable=False)

    event_type: Mapped[EventType] = mapped_column(enum_type(EventType), nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    source_type: Mapped[EventSourceType] = mapped_column(
        enum_type(EventSourceType), nullable=False
    )

    location_name: Mapped[str | None] = mapped_column(String(255))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    payload: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    shipment: Mapped[Shipment] = relationship(back_populates="events")


class Supplier(TimestampMixin, Base):
    """Extensible scaffold for future supplementary supplier datasets.

    No DataCo rows may be loaded here — the dataset has no supplier data.
    """

    __tablename__ = "suppliers"
    __table_args__ = (
        UniqueConstraint(
            "source_system", "source_supplier_id", name="uq_suppliers_source"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="external")
    source_supplier_id: Mapped[int | None] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str | None] = mapped_column(String(100))
    region: Mapped[str | None] = mapped_column(String(100))


class Warehouse(TimestampMixin, Base):
    """Extensible scaffold for future supplementary warehouse datasets."""

    __tablename__ = "warehouses"
    __table_args__ = (
        UniqueConstraint(
            "source_system", "source_warehouse_id", name="uq_warehouses_source"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(50), nullable=False, default="external")
    source_warehouse_id: Mapped[int | None] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str | None] = mapped_column(String(255))
    state: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(100))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))


class InventoryRecord(Base):
    """Point-in-time inventory snapshot. Scaffold for future data."""

    __tablename__ = "inventory_records"
    __table_args__ = (
        Index("ix_inventory_warehouse_product_time", "warehouse_id", "product_id", "snapshot_time"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_type: Mapped[DataOrigin] = mapped_column(
        enum_type(DataOrigin), nullable=False, default=DataOrigin.EXTERNAL
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    warehouse: Mapped[Warehouse | None] = relationship()
    product: Mapped[Product | None] = relationship()


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        Index("ix_risk_entity", "entity_type", "entity_id"),
        Index("ix_risk_assessed_at", "assessed_at"),
        Index("ix_risk_assessments_shipment_assessed", "shipment_id", "assessed_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[RiskEntityType] = mapped_column(
        enum_type(RiskEntityType), nullable=False
    )
    entity_id: Mapped[int | None] = mapped_column(BigInteger)
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipments.id"))

    method: Mapped[RiskMethod] = mapped_column(enum_type(RiskMethod), nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    category: Mapped[str | None] = mapped_column(String(50))
    factors: Mapped[dict | None] = mapped_column(JSONB)
    model_version: Mapped[str | None] = mapped_column(String(60))
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    shipment: Mapped[Shipment | None] = relationship()


class Alert(TimestampMixin, Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_status", "status"),
        Index("ix_alerts_severity", "severity"),
        Index("ix_alerts_shipment_status", "shipment_id", "status"),
        Index("ix_alerts_rule_shipment", "rule_id", "shipment_id"),
        Index("ix_alerts_detected_at", "detected_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(enum_type(AlertSeverity), nullable=False)

    entity_type: Mapped[RiskEntityType | None] = mapped_column(enum_type(RiskEntityType))
    entity_id: Mapped[int | None] = mapped_column(BigInteger)
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipments.id"))
    rule_id: Mapped[str | None] = mapped_column(String(60))

    dedup_key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    status: Mapped[AlertStatus] = mapped_column(
        enum_type(AlertStatus), nullable=False, default=AlertStatus.OPEN
    )
    evidence: Mapped[dict | None] = mapped_column(JSONB)

    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(Text)

    shipment: Mapped[Shipment | None] = relationship()


class IngestionRun(Base):
    """Audit record for a single ingestion execution."""

    __tablename__ = "ingestion_runs"
    __table_args__ = (
        Index("ix_ingestion_runs_status", "status"),
        Index("ix_ingestion_runs_started_at", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_file: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[IngestionStatus] = mapped_column(
        enum_type(IngestionStatus), nullable=False, default=IngestionStatus.RUNNING
    )

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    rows_read: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    error_summary: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    quality_results: Mapped[list[DataQualityResult]] = relationship(
        back_populates="ingestion_run", cascade="all, delete-orphan"
    )


class DataQualityResult(Base):
    """A single data-quality check outcome tied to an ingestion run."""

    __tablename__ = "data_quality_results"
    __table_args__ = (Index("ix_data_quality_results_run", "ingestion_run_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ingestion_run_id: Mapped[int] = mapped_column(
        ForeignKey("ingestion_runs.id"), nullable=False
    )
    check_name: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[DataQualitySeverity] = mapped_column(
        enum_type(DataQualitySeverity), nullable=False
    )
    passed: Mapped[bool] = mapped_column(nullable=False, default=True)
    affected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    details: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    ingestion_run: Mapped[IngestionRun] = relationship(back_populates="quality_results")


class WeatherObservation(Base):
    """External weather data retrieved from a provider (e.g. Open-Meteo).

    Stored with full provenance and separate forecast vs observation times.
    Never used to fabricate historical observations.
    """

    __tablename__ = "weather_observations"
    __table_args__ = (
        Index("ix_weather_location", "latitude", "longitude"),
        Index("ix_weather_retrieval_time", "retrieval_time"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False, default="open-meteo")
    location_name: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)

    kind: Mapped[WeatherKind] = mapped_column(
        enum_type(WeatherKind), nullable=False, default=WeatherKind.CURRENT
    )
    observation_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    forecast_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retrieval_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    precipitation_mm: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    wind_speed_kmh: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    weather_code: Mapped[int | None] = mapped_column(Integer)

    data_origin: Mapped[DataOrigin] = mapped_column(
        enum_type(DataOrigin), nullable=False, default=DataOrigin.EXTERNAL
    )
    raw_response: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MonitoringState(TimestampMixin, Base):
    """Per-rule condition state used to create alerts only on false->true transitions.

    This prevents a resolved alert from being recreated every run while its
    condition is still active; a new alert is only produced after the condition
    clears and later reoccurs.
    """

    __tablename__ = "monitoring_states"
    __table_args__ = (
        UniqueConstraint(
            "rule_id", "entity_type", "entity_id", name="uq_monitoring_states_rule_entity"
        ),
        Index("ix_monitoring_states_is_triggered", "is_triggered"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_type: Mapped[RiskEntityType] = mapped_column(
        enum_type(RiskEntityType), nullable=False, default=RiskEntityType.SHIPMENT
    )
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False)

    is_triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    first_triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

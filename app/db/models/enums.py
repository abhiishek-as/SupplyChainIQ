"""Enumerations used across the database models.

Enums are stored as ``VARCHAR`` with a ``CHECK`` constraint
(``native_enum=False``) rather than native PostgreSQL enum types. This keeps
migrations simpler and lets values evolve without complex ``ALTER TYPE`` steps.
"""

from __future__ import annotations

from enum import Enum

from sqlalchemy import Enum as SAEnum


class DataOrigin(str, Enum):
    """Provenance of a record: historical data, simulation, external, model."""

    HISTORICAL = "historical"
    SIMULATED = "simulated"
    EXTERNAL = "external"
    PREDICTED = "predicted"


class ShipmentStatus(str, Enum):
    """Derived current shipment status (from accepted event history)."""

    UNKNOWN = "unknown"
    CREATED = "created"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    DELAY_REPORTED = "delay_reported"
    WEATHER_RISK = "weather_risk"
    OUT_FOR_DELIVERY = "out_for_delivery"
    ARRIVED_AT_WAREHOUSE = "arrived_at_warehouse"
    DELIVERED = "delivered"
    CANCELED = "canceled"


class EventType(str, Enum):
    """Shipment lifecycle event types."""

    CREATED = "created"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    DELAY_REPORTED = "delay_reported"
    WEATHER_RISK = "weather_risk"
    OUT_FOR_DELIVERY = "out_for_delivery"
    ARRIVED_AT_WAREHOUSE = "arrived_at_warehouse"
    DELIVERED = "delivered"


class EventSourceType(str, Enum):
    """Source of a shipment event. Never implies real carrier/GPS tracking."""

    HISTORICAL = "historical"
    SIMULATOR = "simulator"
    API = "api"
    EXTERNAL = "external"
    SYSTEM = "system"


class AlertSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class RiskMethod(str, Enum):
    RULE = "rule"
    PREDICTION = "prediction"
    COMPOSITE = "composite"


class RiskEntityType(str, Enum):
    SHIPMENT = "shipment"
    SUPPLIER = "supplier"
    WAREHOUSE = "warehouse"
    INVENTORY = "inventory"


class IngestionStatus(str, Enum):
    """Lifecycle of an ingestion run."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class DataQualitySeverity(str, Enum):
    """Severity of a data-quality check result."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class WeatherKind(str, Enum):
    """Whether a weather reading is an observation or a forecast."""

    CURRENT = "current"
    FORECAST = "forecast"



def enum_type(enum_cls: type[Enum]) -> SAEnum:
    """Build a portable, validated ``VARCHAR``-backed enum column type."""
    length = max(len(member.value) for member in enum_cls)
    return SAEnum(
        enum_cls,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda members: [m.value for m in members],
        length=max(length, 20),
        name=f"{enum_cls.__name__.lower()}_enum",
    )

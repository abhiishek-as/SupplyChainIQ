"""ORM models package.

Importing this package registers every model on ``Base.metadata`` so Alembic
autogenerate and ``create_all`` see the full schema.
"""

from app.db.models.entities import (
    Alert,
    Customer,
    DataQualityResult,
    IngestionRun,
    InventoryRecord,
    MonitoringState,
    Order,
    OrderItem,
    Product,
    RiskAssessment,
    Shipment,
    ShipmentEvent,
    Supplier,
    Warehouse,
    WeatherObservation,
)

__all__ = [
    "Alert",
    "Customer",
    "DataQualityResult",
    "IngestionRun",
    "InventoryRecord",
    "MonitoringState",
    "Order",
    "OrderItem",
    "Product",
    "RiskAssessment",
    "Shipment",
    "ShipmentEvent",
    "Supplier",
    "Warehouse",
    "WeatherObservation",
]

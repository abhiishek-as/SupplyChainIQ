"""ORM models package.

Importing this package registers every model on ``Base.metadata`` so Alembic
autogenerate and ``create_all`` see the full schema.
"""

from app.db.models.entities import (
    Alert,
    Customer,
    InventoryRecord,
    Order,
    OrderItem,
    Product,
    RiskAssessment,
    Shipment,
    ShipmentEvent,
    Supplier,
    Warehouse,
)

__all__ = [
    "Alert",
    "Customer",
    "InventoryRecord",
    "Order",
    "OrderItem",
    "Product",
    "RiskAssessment",
    "Shipment",
    "ShipmentEvent",
    "Supplier",
    "Warehouse",
]

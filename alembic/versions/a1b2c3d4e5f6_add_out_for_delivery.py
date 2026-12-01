"""add out_for_delivery to shipment status and event type enums

Revision ID: a1b2c3d4e5f6
Revises: 66d3baf65143
Create Date: 2026-12-01

Enums are stored as VARCHAR + CHECK constraints, so adding a value requires
recreating the two affected CHECK constraints.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "66d3baf65143"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SHIPMENT_STATUSES_WITH_OUT = (
    "unknown", "created", "picked_up", "in_transit", "delay_reported",
    "weather_risk", "out_for_delivery", "arrived_at_warehouse", "delivered", "canceled",
)
_EVENT_TYPES_WITH_OUT = (
    "created", "picked_up", "in_transit", "delay_reported", "weather_risk",
    "out_for_delivery", "arrived_at_warehouse", "delivered",
)

_SHIPMENT_STATUSES_OLD = (
    "unknown", "created", "picked_up", "in_transit", "delay_reported",
    "weather_risk", "arrived_at_warehouse", "delivered", "canceled",
)
_EVENT_TYPES_OLD = (
    "created", "picked_up", "in_transit", "delay_reported", "weather_risk",
    "arrived_at_warehouse", "delivered",
)


def _values(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _replace_constraints(statuses: tuple[str, ...], event_types: tuple[str, ...]) -> None:
    op.execute("ALTER TABLE shipments DROP CONSTRAINT IF EXISTS ck_shipments_shipmentstatus_enum")
    op.execute(
        "ALTER TABLE shipments ADD CONSTRAINT ck_shipments_shipmentstatus_enum "
        f"CHECK (current_status IN ({_values(statuses)}))"
    )
    op.execute(
        "ALTER TABLE shipment_events DROP CONSTRAINT IF EXISTS ck_shipment_events_eventtype_enum"
    )
    op.execute(
        "ALTER TABLE shipment_events ADD CONSTRAINT ck_shipment_events_eventtype_enum "
        f"CHECK (event_type IN ({_values(event_types)}))"
    )


def upgrade() -> None:
    _replace_constraints(_SHIPMENT_STATUSES_WITH_OUT, _EVENT_TYPES_WITH_OUT)


def downgrade() -> None:
    _replace_constraints(_SHIPMENT_STATUSES_OLD, _EVENT_TYPES_OLD)

"""Read services for shipments and orders (Phase 3)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import String, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Order, Shipment, ShipmentEvent
from app.db.models.enums import ShipmentStatus

# Map a friendly "risk" filter to the underlying DataCo Delivery Status.
RISK_TO_DELIVERY_STATUS = {
    "late": "Late delivery",
    "on_time": "Shipping on time",
    "ahead": "Advance shipping",
    "canceled": "Shipping canceled",
}

# Columns allowed for register sorting.
SORT_COLUMNS = {
    "id": Shipment.id,
    "expected_delivery_at": Shipment.expected_delivery_at,
    "shipped_at": Shipment.shipped_at,
    "current_status": Shipment.current_status,
    "delivery_status": Shipment.delivery_status,
    "source_order_id": Order.source_order_id,
    "order_datetime": Order.order_datetime,
}


@dataclass
class PageResult:
    items: list
    total: int


def list_shipments(
    session: Session,
    *,
    limit: int,
    offset: int,
    status: ShipmentStatus | None = None,
    delivery_status: str | None = None,
    risk: str | None = None,
    order_id: int | None = None,
    source_order_id: int | None = None,
    search: str | None = None,
    sort_by: str = "id",
    sort_dir: str = "asc",
) -> PageResult:
    conditions = []
    if status is not None:
        conditions.append(Shipment.current_status == status)
    if risk is not None:
        delivery_status = RISK_TO_DELIVERY_STATUS.get(risk, delivery_status)
    if delivery_status is not None:
        conditions.append(Shipment.delivery_status == delivery_status)
    if order_id is not None:
        conditions.append(Shipment.order_id == order_id)

    needs_order = (
        source_order_id is not None
        or bool(search)
        or sort_by in ("source_order_id", "order_datetime")
    )
    base = select(Shipment)
    count_base = select(func.count()).select_from(Shipment)
    if needs_order:
        base = base.join(Order, Shipment.order_id == Order.id)
        count_base = count_base.join(Order, Shipment.order_id == Order.id)

    if source_order_id is not None:
        conditions.append(Order.source_order_id == source_order_id)
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                func.cast(Shipment.id, String).ilike(term),
                func.cast(Order.source_order_id, String).ilike(term),
                Shipment.delivery_status.ilike(term),
                func.cast(Shipment.current_status, String).ilike(term),
                Order.order_country.ilike(term),
                Order.order_region.ilike(term),
            )
        )

    if conditions:
        base = base.where(*conditions)
        count_base = count_base.where(*conditions)

    total = int(session.scalar(count_base) or 0)
    sort_column = SORT_COLUMNS.get(sort_by, Shipment.id)
    ordering = sort_column.asc() if sort_dir == "asc" else sort_column.desc()
    items = list(
        session.scalars(
            base.options(selectinload(Shipment.order))
            .order_by(ordering, Shipment.id.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PageResult(items=items, total=total)


def get_shipment(session: Session, shipment_id: int) -> Shipment | None:
    return session.scalars(
        select(Shipment)
        .options(selectinload(Shipment.order))
        .where(Shipment.id == shipment_id)
    ).first()


def list_shipment_events(
    session: Session, shipment_id: int, *, limit: int, offset: int
) -> PageResult | None:
    """Return event history (oldest first) or None if the shipment is unknown."""
    exists = session.scalar(select(Shipment.id).where(Shipment.id == shipment_id))
    if exists is None:
        return None
    total = int(
        session.scalar(
            select(func.count())
            .select_from(ShipmentEvent)
            .where(ShipmentEvent.shipment_id == shipment_id)
        )
        or 0
    )
    events = list(
        session.scalars(
            select(ShipmentEvent)
            .where(ShipmentEvent.shipment_id == shipment_id)
            .order_by(ShipmentEvent.event_time.asc(), ShipmentEvent.id.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PageResult(items=events, total=total)


def get_order(session: Session, order_id: int) -> Order | None:
    return session.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.shipments))
        .where(Order.id == order_id)
    ).first()

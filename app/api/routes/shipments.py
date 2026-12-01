"""Shipment read endpoints (Phase 3)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.models import Order, Shipment, ShipmentEvent
from app.db.models.enums import ShipmentStatus
from app.db.session import get_db
from app.schemas.common import Page
from app.schemas.shipments import (
    OrderSummary,
    ShipmentDetail,
    ShipmentEventRead,
    ShipmentSummary,
)
from app.services import shipments as shipments_service

router = APIRouter(prefix="/api/v1", tags=["shipments"])

RiskFilter = Literal["late", "on_time", "ahead", "canceled"]
SortField = Literal[
    "id",
    "expected_delivery_at",
    "shipped_at",
    "current_status",
    "delivery_status",
    "source_order_id",
    "order_datetime",
]


def _order_summary(order: Order) -> OrderSummary:
    return OrderSummary(
        order_id=order.id,
        source_order_id=order.source_order_id,
        order_status=order.order_status,
        market=order.market,
        order_country=order.order_country,
        order_region=order.order_region,
    )


def _summary(shipment: Shipment) -> ShipmentSummary:
    return ShipmentSummary(
        id=shipment.id,
        order_id=shipment.order_id,
        source_order_id=shipment.order.source_order_id,
        shipping_mode=shipment.shipping_mode,
        current_status=shipment.current_status.value,
        delivery_status=shipment.delivery_status,
        shipped_at=shipment.shipped_at,
        expected_delivery_at=shipment.expected_delivery_at,
        order_country=shipment.order.order_country,
        order_region=shipment.order.order_region,
        data_origin=shipment.data_origin.value,
    )


def _detail(shipment: Shipment) -> ShipmentDetail:
    base = _summary(shipment)
    return ShipmentDetail(
        **base.model_dump(),
        scheduled_days=shipment.scheduled_days,
        actual_days=shipment.actual_days,
        actual_delivery_at=shipment.actual_delivery_at,
        created_at=shipment.created_at,
        updated_at=shipment.updated_at,
        order=_order_summary(shipment.order),
    )


def _event(event: ShipmentEvent) -> ShipmentEventRead:
    return ShipmentEventRead(
        id=event.id,
        event_id=event.event_id,
        event_type=event.event_type.value,
        event_time=event.event_time,
        ingested_at=event.ingested_at,
        source_type=event.source_type.value,
        location_name=event.location_name,
        latitude=float(event.latitude) if event.latitude is not None else None,
        longitude=float(event.longitude) if event.longitude is not None else None,
    )


@router.get("/shipments", response_model=Page[ShipmentSummary])
def list_shipments(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    shipment_status: Annotated[ShipmentStatus | None, Query(alias="status")] = None,
    risk: Annotated[RiskFilter | None, Query()] = None,
    delivery_status: Annotated[str | None, Query(max_length=40)] = None,
    order_id: Annotated[int | None, Query(ge=1)] = None,
    source_order_id: Annotated[int | None, Query(ge=1)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: Annotated[SortField, Query()] = "id",
    order: Annotated[Literal["asc", "desc"], Query()] = "asc",
    db: Session = Depends(get_db),
) -> Page[ShipmentSummary]:
    result = shipments_service.list_shipments(
        db,
        limit=limit,
        offset=offset,
        status=shipment_status,
        delivery_status=delivery_status,
        risk=risk,
        order_id=order_id,
        source_order_id=source_order_id,
        search=q,
        sort_by=sort,
        sort_dir=order,
    )
    return Page(
        items=[_summary(s) for s in result.items],
        total=result.total,
        limit=limit,
        offset=offset,
    )


@router.get("/shipments/{shipment_id}", response_model=ShipmentDetail)
def get_shipment(shipment_id: int, db: Session = Depends(get_db)) -> ShipmentDetail:
    shipment = shipments_service.get_shipment(db, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    return _detail(shipment)


@router.get("/shipments/{shipment_id}/events", response_model=Page[ShipmentEventRead])
def get_shipment_events(
    shipment_id: int,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
) -> Page[ShipmentEventRead]:
    result = shipments_service.list_shipment_events(
        db, shipment_id, limit=limit, offset=offset
    )
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    return Page(
        items=[_event(e) for e in result.items],
        total=result.total,
        limit=limit,
        offset=offset,
    )

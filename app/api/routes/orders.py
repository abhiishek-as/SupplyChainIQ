"""Order read endpoints (Phase 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import Order
from app.db.session import get_db
from app.schemas.shipments import OrderDetail, OrderItemRead
from app.services import shipments as shipments_service

router = APIRouter(prefix="/api/v1", tags=["orders"])


def _order_detail(order: Order) -> OrderDetail:
    return OrderDetail(
        id=order.id,
        source_order_id=order.source_order_id,
        order_datetime=order.order_datetime,
        order_status=order.order_status,
        payment_type=order.payment_type,
        shipping_mode=order.shipping_mode,
        market=order.market,
        order_country=order.order_country,
        order_region=order.order_region,
        data_origin=order.data_origin.value,
        items=[
            OrderItemRead(
                id=item.id,
                source_order_item_id=item.source_order_item_id,
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=item.unit_price,
                item_total=item.item_total,
                sales=item.sales,
            )
            for item in order.items
        ],
        shipment_ids=[shipment.id for shipment in order.shipments],
    )


@router.get("/orders/{order_id}", response_model=OrderDetail)
def get_order(order_id: int, db: Session = Depends(get_db)) -> OrderDetail:
    order = shipments_service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _order_detail(order)

"""Seed clearly-labelled simulated shipment fixtures for monitoring demos (Phase 4).

Creates ``data_origin=simulated`` orders/shipments with a **valid expected-delivery
schedule relative to --as-of** and matching simulated events. It never modifies,
re-labels or attaches events to historical DataCo rows.

Usage (PowerShell, repository root):

    python scripts/seed_simulated_shipments.py --scenario overdue --count 2
    python scripts/seed_simulated_shipments.py --scenario inactive --as-of 2026-12-01T12:00:00Z
    python scripts/seed_simulated_shipments.py --scenario delay --dry-run
"""

from __future__ import annotations

import argparse
import sys
import zlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.models import (  # noqa: E402
    Customer,
    Order,
    OrderItem,
    Product,
    Shipment,
    ShipmentEvent,
)
from app.db.models.enums import (  # noqa: E402
    DataOrigin,
    EventSourceType,
    EventType,
    ShipmentStatus,
)
from app.db.session import get_sessionmaker  # noqa: E402

SOURCE_SYSTEM = "simulator"
SCENARIOS = ("on_time", "due_soon", "overdue", "overdue_critical", "inactive", "delay")


def _stable_int(key: str, span: int = 1_000_000) -> int:
    return zlib.crc32(key.encode("utf-8")) % span


def _expected_delivery(scenario: str, as_of: datetime) -> datetime:
    if scenario == "on_time":
        return as_of + timedelta(days=2)
    if scenario == "due_soon":
        return as_of + timedelta(hours=12)
    if scenario == "overdue":
        return as_of - timedelta(days=2)
    if scenario == "overdue_critical":
        return as_of - timedelta(days=6)
    if scenario in ("inactive", "delay"):
        return as_of + timedelta(days=1)
    raise ValueError(f"Unknown scenario: {scenario}")


def _get_or_create_customer(session: Session, source_id: int) -> Customer:
    customer = session.scalar(
        select(Customer).where(
            Customer.source_system == SOURCE_SYSTEM,
            Customer.source_customer_id == source_id,
        )
    )
    if customer is not None:
        return customer
    customer = Customer(
        source_system=SOURCE_SYSTEM,
        source_customer_id=source_id,
        segment="Simulated",
        city="Simulated",
        country="Simulated",
    )
    session.add(customer)
    session.flush()
    return customer


def _get_or_create_product(session: Session, source_id: int) -> Product:
    product = session.scalar(
        select(Product).where(
            Product.source_system == SOURCE_SYSTEM,
            Product.source_product_id == source_id,
        )
    )
    if product is not None:
        return product
    product = Product(
        source_system=SOURCE_SYSTEM,
        source_product_id=source_id,
        name="Simulated Product",
        price=Decimal("600.00"),
    )
    session.add(product)
    session.flush()
    return product


def _add_events(session: Session, shipment: Shipment, key: str, scenario: str, as_of: datetime) -> None:
    specs = [
        (EventType.CREATED, as_of - timedelta(days=2)),
        (EventType.PICKED_UP, as_of - timedelta(days=1, hours=12)),
        (EventType.IN_TRANSIT, as_of - timedelta(days=1)),
    ]
    if scenario == "delay":
        specs.append((EventType.DELAY_REPORTED, as_of - timedelta(hours=12)))

    ingested_at = (
        as_of - timedelta(hours=30) if scenario == "inactive" else as_of - timedelta(hours=1)
    )
    for event_type, event_time in specs:
        event_id = f"{key}:{event_type.value}"
        exists = session.scalar(select(ShipmentEvent).where(ShipmentEvent.event_id == event_id))
        if exists is not None:
            continue
        session.add(
            ShipmentEvent(
                event_id=event_id,
                shipment_id=shipment.id,
                event_type=event_type,
                event_time=event_time,
                ingested_at=ingested_at,
                source_type=EventSourceType.SIMULATOR,
                payload={"simulated": True, "scenario": scenario},
            )
        )
    session.flush()


def seed_simulated_shipments(
    session: Session,
    *,
    as_of: datetime | None = None,
    scenario: str = "overdue",
    count: int = 1,
    prefix: str = "simdemo",
    commit: bool = False,
) -> list[int]:
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {SCENARIOS}")
    if count <= 0:
        raise ValueError("count must be positive")
    as_of = as_of or datetime.now(timezone.utc)
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)

    shipment_ids: list[int] = []
    for index in range(count):
        key = f"{prefix}:{index}"
        existing = session.scalar(
            select(Shipment).where(
                Shipment.source_system == SOURCE_SYSTEM,
                Shipment.source_shipment_key == key,
            )
        )
        if existing is not None:
            shipment_ids.append(existing.id)
            continue

        seed = _stable_int(key)
        customer = _get_or_create_customer(session, 5_000_000 + _stable_int(f"cust:{prefix}"))
        product = _get_or_create_product(session, 6_000_000 + _stable_int(f"prod:{prefix}"))

        order = Order(
            source_system=SOURCE_SYSTEM,
            source_order_id=7_000_000 + seed,
            customer_id=customer.id,
            order_datetime=as_of - timedelta(days=2),
            order_status="PROCESSING",
            payment_type="SIMULATED",
            shipping_mode="Standard Class",
            market="Simulated",
            order_region="Simulated",
            order_country="Simulated",
            data_origin=DataOrigin.SIMULATED,
        )
        session.add(order)
        session.flush()

        session.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                source_system=SOURCE_SYSTEM,
                source_order_item_id=8_000_000 + seed,
                quantity=1,
                unit_price=Decimal("600.00"),
                item_total=Decimal("600.00"),
                sales=Decimal("600.00"),
            )
        )

        current_status = (
            ShipmentStatus.DELAY_REPORTED if scenario == "delay" else ShipmentStatus.IN_TRANSIT
        )
        shipment = Shipment(
            order_id=order.id,
            source_system=SOURCE_SYSTEM,
            source_shipment_key=key,
            shipping_mode="Standard Class",
            scheduled_days=3,
            shipped_at=as_of - timedelta(days=1),
            expected_delivery_at=_expected_delivery(scenario, as_of),
            delivery_status=None,
            current_status=current_status,
            data_origin=DataOrigin.SIMULATED,
        )
        session.add(shipment)
        session.flush()

        _add_events(session, shipment, key, scenario, as_of)
        shipment_ids.append(shipment.id)

    session.flush()
    if commit:
        session.commit()
    return shipment_ids


def _parse_as_of(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed labelled simulated shipment fixtures.")
    parser.add_argument("--scenario", choices=SCENARIOS, default="overdue")
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--prefix", default="simdemo")
    parser.add_argument("--as-of", default=None, help="ISO 8601 reference time (UTC).")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    as_of = _parse_as_of(args.as_of)
    session = get_sessionmaker()()
    try:
        ids = seed_simulated_shipments(
            session,
            as_of=as_of,
            scenario=args.scenario,
            count=args.count,
            prefix=args.prefix,
            commit=not args.dry_run,
        )
        if args.dry_run:
            session.rollback()
    finally:
        session.close()

    print(f"Seeded simulated shipments ({args.scenario}) as_of={as_of.isoformat()}")
    print(f"  shipment_ids: {ids}")
    print("  note: data_origin=simulated, source_type=simulator; historical rows untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

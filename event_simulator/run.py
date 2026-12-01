"""Shipment event simulator (Phase 3).

Generates clearly-labelled *simulated* lifecycle events for existing shipments.
Not real carrier or GPS data. Event IDs are deterministic so re-running the
simulator does not create duplicates.
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.db.models import Shipment  # noqa: E402
from app.db.models.enums import EventSourceType, EventType  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.services.events import ShipmentNotFoundError, ingest_shipment_event  # noqa: E402


def _lifecycle_for(seed: int, shipment_id: int) -> list[EventType]:
    events = [EventType.CREATED, EventType.PICKED_UP, EventType.IN_TRANSIT]
    rng = random.Random(seed + shipment_id)
    if rng.random() < 0.35:
        events.append(EventType.DELAY_REPORTED)
    events.extend([EventType.OUT_FOR_DELIVERY, EventType.DELIVERED])
    return events


def simulate_shipment(session, shipment: Shipment, seed: int) -> int:
    """Generate a deterministic lifecycle for one shipment; return created count."""
    now = datetime.now(timezone.utc)
    base = (shipment.shipped_at or now) - timedelta(days=2)
    created = 0
    for index, event_type in enumerate(_lifecycle_for(seed, shipment.id)):
        event_time = base + timedelta(hours=index * 6)
        result = ingest_shipment_event(
            session,
            shipment_id=shipment.id,
            event_id=f"sim-{shipment.id}-{event_type.value}",
            event_type=event_type,
            event_time=event_time,
            source_type=EventSourceType.SIMULATOR,
            payload={"simulated": True, "note": "Synthetic demonstration event"},
        )
        created += 1 if result.created else 0
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate simulated shipment lifecycle events.")
    parser.add_argument("--limit", type=int, default=5, help="Number of shipments to simulate.")
    parser.add_argument("--shipment-id", type=int, default=None, help="Simulate one shipment by id.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    args = parser.parse_args(argv)

    session = get_sessionmaker()()
    total_created = 0
    total_duplicate = 0
    try:
        if args.shipment_id is not None:
            shipments = [session.get(Shipment, args.shipment_id)]
            if shipments[0] is None:
                raise ShipmentNotFoundError(args.shipment_id)
        else:
            shipments = list(
                session.scalars(select(Shipment).order_by(Shipment.id).limit(args.limit)).all()
            )

        if not shipments:
            print("No shipments found. Run the historical ingestion first.", file=sys.stderr)
            return 1

        for shipment in shipments:
            created = simulate_shipment(session, shipment, args.seed)
            session.commit()
            total_created += created
            total_duplicate += (len(_lifecycle_for(args.seed, shipment.id)) - created)

        print("Simulator complete")
        print(f"  shipments        : {len(shipments)}")
        print(f"  events_created   : {total_created}")
        print(f"  events_duplicate : {total_duplicate}")
        print("  note             : events are SIMULATED, not real carrier/GPS data")
        return 0
    except ShipmentNotFoundError as exc:
        session.rollback()
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())

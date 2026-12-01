"""Run Phase 4 monitoring (alerts + risk index).

Usage (PowerShell, repository root, after `python -m alembic upgrade head`):

    python scripts/run_monitoring.py
    python scripts/run_monitoring.py --now 2026-12-01T12:00:00Z
    python scripts/run_monitoring.py --dry-run

Evaluates operational (non-terminal, non-historical) shipments only. Historical
DataCo records are never treated as operational.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.services.monitoring import MonitoringConfig, run_monitoring  # noqa: E402


def _parse_now(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run shipment monitoring (Phase 4).")
    parser.add_argument("--now", default=None, help="ISO 8601 evaluation time (UTC).")
    parser.add_argument("--dry-run", action="store_true", help="Evaluate without persisting.")
    parser.add_argument("--json", dest="json_out", default=None, help="Write summary JSON.")
    args = parser.parse_args(argv)

    now = _parse_now(args.now)
    session = get_sessionmaker()()
    try:
        summary = run_monitoring(
            session,
            now=now,
            config=MonitoringConfig.from_settings(get_settings()),
            commit=not args.dry_run,
        )
        if args.dry_run:
            session.rollback()
    finally:
        session.close()

    data = asdict(summary)
    print("Monitoring complete" + (" (dry run)" if args.dry_run else ""))
    print(f"  evaluated_at     : {now.isoformat()}")
    for key, value in data.items():
        print(f"  {key:<17}: {value}")

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"evaluated_at": now.isoformat(), **data}, indent=2), encoding="utf-8")
        print(f"  wrote summary    : {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

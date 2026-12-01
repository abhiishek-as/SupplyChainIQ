"""CLI for the historical DataCo ingestion pipeline.

Usage (PowerShell, repository root, after `python -m alembic upgrade head`):

    python -m pipelines.ingestion.run
    python -m pipelines.ingestion.run --limit 5000 --batch-size 5000
    python -m pipelines.ingestion.run --path data/raw/DataCoSupplyChainDataset.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from pipelines.ingestion.dataco import IngestionError, ingest_dataco  # noqa: E402
from pipelines.ingestion.schema import SOURCE_FILE_DEFAULT  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Ingest the DataCo dataset into PostgreSQL.")
    parser.add_argument("--path", default=SOURCE_FILE_DEFAULT, help="Path to the DataCo CSV.")
    parser.add_argument(
        "--batch-size", type=int, default=settings.ingestion_batch_size,
        help="Rows per batch.",
    )
    parser.add_argument("--limit", type=int, default=None, help="Maximum rows to ingest.")
    args = parser.parse_args(argv)

    session = get_sessionmaker()()
    try:
        summary = ingest_dataco(
            session, args.path, batch_size=args.batch_size, limit=args.limit, commit=True
        )
    except (FileNotFoundError, IngestionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()

    print("Ingestion complete")
    print(f"  run_id        : {summary.run_id}")
    print(f"  status        : {summary.status}")
    print(f"  rows_read     : {summary.rows_read}")
    print(f"  rows_inserted : {summary.rows_inserted}")
    print(f"  rows_skipped  : {summary.rows_skipped}")
    print(f"  rows_failed   : {summary.rows_failed}")
    print(f"  entities      : {summary.details.get('entities')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

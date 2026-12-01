"""Historical DataCo ingestion pipeline (Phase 3).

Reads the verified DataCo CSV in batches, validates and transforms each record,
and upserts customers, products, orders, order items and shipments using
PostgreSQL ``ON CONFLICT DO NOTHING`` for idempotency. Every run is recorded in
``ingestion_runs`` with data-quality results. The source file is never modified.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import (
    Customer,
    DataQualityResult,
    IngestionRun,
    Order,
    OrderItem,
    Product,
    Shipment,
)
from app.db.models.enums import DataQualitySeverity, IngestionStatus
from pipelines.ingestion.schema import (
    MAPPED_COLUMNS,
    PII_COLUMNS,
    REQUIRED_COLUMNS,
    SOURCE_FILE_DEFAULT,
    SOURCE_SYSTEM,
)
from pipelines.ingestion.transform import (
    RowValidationError,
    TransformedRow,
    transform_record,
)


class IngestionError(RuntimeError):
    """Fatal ingestion error (e.g. missing required columns)."""

    def __init__(self, message: str, run_id: int | None = None) -> None:
        super().__init__(message)
        self.run_id = run_id


@dataclass
class IngestionSummary:
    run_id: int
    status: str
    rows_read: int
    rows_inserted: int
    rows_skipped: int
    rows_failed: int
    error_summary: str | None
    details: dict[str, Any]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _detect_encoding(path: Path, sample_bytes: int = 1 << 20) -> str:
    with open(path, "rb") as handle:
        sample = handle.read(sample_bytes)
    try:
        sample.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "latin-1"


def _read_header(path: Path) -> tuple[str, list[str], list[str]]:
    """Return encoding plus raw and whitespace-stripped header names."""
    encoding = _detect_encoding(path)
    header_df = pd.read_csv(path, encoding=encoding, nrows=0)
    raw = list(header_df.columns)
    stripped = [c.strip() for c in raw]
    return encoding, raw, stripped


def _dedupe(rows: Iterable[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    seen: dict[Any, dict[str, Any]] = {}
    for row in rows:
        value = row.get(key)
        if value is None or value in seen:
            continue
        seen[value] = row
    return list(seen.values())


def _upsert(session: Session, model: type, rows: Sequence[dict[str, Any]], index_elements: list[str]) -> int:
    if not rows:
        return 0
    # PostgreSQL/psycopg limit a statement to 65535 parameters. Split large
    # batches so a multi-row VALUES insert stays below that limit.
    column_count = max(1, len(rows[0]))
    max_rows_per_statement = max(1, 60000 // column_count)
    inserted = 0
    for start in range(0, len(rows), max_rows_per_statement):
        chunk = list(rows[start : start + max_rows_per_statement])
        statement = (
            pg_insert(model)
            .values(chunk)
            .on_conflict_do_nothing(index_elements=index_elements)
            .returning(model.id)
        )
        # RETURNING yields only rows actually inserted (rowcount is unreliable
        # for multi-row ON CONFLICT statements).
        inserted += len(session.execute(statement).all())
    return inserted


def _id_map(session: Session, model: type, source_column, ids: Sequence[int]) -> dict[int, int]:
    if not ids:
        return {}
    result = session.execute(
        select(model.id, source_column).where(
            model.source_system == SOURCE_SYSTEM,
            source_column.in_(list(ids)),
        )
    ).all()
    return {source: pk for pk, source in result}


def _load_batch(
    session: Session, transformed: Sequence[TransformedRow]
) -> tuple[int, int, dict[str, int]]:
    """Upsert one batch; return (items_inserted, items_skipped, entity counts)."""
    counts = {"customers": 0, "products": 0, "orders": 0, "order_items": 0, "shipments": 0}
    if not transformed:
        return 0, 0, counts

    customers = _dedupe((t.customer for t in transformed if t.customer), "source_customer_id")
    products = _dedupe((t.product for t in transformed if t.product), "source_product_id")
    orders = _dedupe((t.order for t in transformed), "source_order_id")
    items = _dedupe((t.order_item for t in transformed), "source_order_item_id")
    shipments = _dedupe((t.shipment for t in transformed), "order_source_id")

    counts["customers"] = _upsert(
        session, Customer, customers, ["source_system", "source_customer_id"]
    )
    customer_map = _id_map(
        session, Customer, Customer.source_customer_id,
        [c["source_customer_id"] for c in customers],
    )

    counts["products"] = _upsert(
        session, Product, products, ["source_system", "source_product_id"]
    )
    product_map = _id_map(
        session, Product, Product.source_product_id,
        [p["source_product_id"] for p in products],
    )

    order_rows: list[dict[str, Any]] = []
    for order in orders:
        row = {k: v for k, v in order.items() if k != "customer_source_id"}
        customer_source = order.get("customer_source_id")
        row["customer_id"] = customer_map.get(customer_source) if customer_source is not None else None
        order_rows.append(row)
    counts["orders"] = _upsert(
        session, Order, order_rows, ["source_system", "source_order_id"]
    )
    order_map = _id_map(
        session, Order, Order.source_order_id, [o["source_order_id"] for o in orders]
    )

    item_rows: list[dict[str, Any]] = []
    for item in items:
        order_id = order_map.get(item["order_source_id"])
        if order_id is None:
            continue
        row = {
            k: v
            for k, v in item.items()
            if k not in ("order_source_id", "product_source_id")
        }
        row["order_id"] = order_id
        product_source = item.get("product_source_id")
        row["product_id"] = product_map.get(product_source) if product_source is not None else None
        item_rows.append(row)
    items_inserted = _upsert(
        session, OrderItem, item_rows, ["source_system", "source_order_item_id"]
    )
    counts["order_items"] = items_inserted

    shipment_rows: list[dict[str, Any]] = []
    for shipment in shipments:
        order_id = order_map.get(shipment["order_source_id"])
        if order_id is None:
            continue
        row = {k: v for k, v in shipment.items() if k != "order_source_id"}
        row["order_id"] = order_id
        shipment_rows.append(row)
    counts["shipments"] = _upsert(
        session, Shipment, shipment_rows, ["source_system", "source_shipment_key"]
    )

    skipped = max(0, len(item_rows) - items_inserted)
    return items_inserted, skipped, counts


def _add_quality(
    session: Session,
    run_id: int,
    check_name: str,
    severity: DataQualitySeverity,
    passed: bool,
    affected_count: int,
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        DataQualityResult(
            ingestion_run_id=run_id,
            check_name=check_name,
            severity=severity,
            passed=passed,
            affected_count=affected_count,
            details=details or {},
        )
    )


def ingest_dataco(
    session: Session,
    csv_path: str | Path = SOURCE_FILE_DEFAULT,
    *,
    batch_size: int = 5000,
    limit: int | None = None,
    commit: bool = True,
    source_name: str = SOURCE_SYSTEM,
) -> IngestionSummary:
    """Ingest the DataCo CSV. Idempotent: re-running does not duplicate rows."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Source file not found: {path}")
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    encoding, raw_columns, stripped_columns = _read_header(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in stripped_columns]

    started_at = _utcnow()
    run = IngestionRun(
        source_name=source_name,
        source_file=str(path),
        status=IngestionStatus.RUNNING,
        started_at=started_at,
        details={"encoding": encoding},
    )
    session.add(run)
    session.flush()

    _add_quality(
        session, run.id, "required_columns_present", DataQualitySeverity.ERROR,
        passed=not missing, affected_count=len(missing), details={"missing": missing},
    )
    pii_present = sorted(PII_COLUMNS & set(stripped_columns))
    _add_quality(
        session, run.id, "pii_columns_excluded", DataQualitySeverity.INFO,
        passed=True, affected_count=0, details={"excluded_columns": pii_present},
    )

    if missing:
        run.status = IngestionStatus.FAILED
        run.finished_at = _utcnow()
        run.error_summary = f"Missing required columns: {missing}"
        session.flush()
        if commit:
            session.commit()
        raise IngestionError(f"Missing required columns: {missing}", run_id=run.id)

    usecols = [c for c in raw_columns if c.strip() in MAPPED_COLUMNS]

    rows_read = rows_inserted = rows_skipped = rows_failed = 0
    entity_counts = {"customers": 0, "products": 0, "orders": 0, "order_items": 0, "shipments": 0}
    failures_sample: list[dict[str, Any]] = []
    processed = 0

    try:
        reader = pd.read_csv(
            path,
            encoding=encoding,
            chunksize=batch_size,
            usecols=usecols,
            dtype=str,
            keep_default_na=False,
        )
        for chunk in reader:
            chunk.columns = [c.strip() for c in chunk.columns]
            records = chunk.to_dict("records")

            if limit is not None:
                remaining = limit - processed
                if remaining <= 0:
                    break
                if len(records) > remaining:
                    records = records[:remaining]

            rows_read += len(records)
            transformed: list[TransformedRow] = []
            for record in records:
                try:
                    transformed.append(transform_record(record))
                except RowValidationError as exc:
                    rows_failed += 1
                    if len(failures_sample) < 25:
                        failures_sample.append(
                            {
                                "error": str(exc),
                                "order_id": record.get("Order Id"),
                                "item_id": record.get("Order Item Id"),
                            }
                        )

            inserted, skipped, counts = _load_batch(session, transformed)
            rows_inserted += inserted
            rows_skipped += skipped
            for key, value in counts.items():
                entity_counts[key] += value

            processed += len(records)
            run.rows_read = rows_read
            run.rows_inserted = rows_inserted
            run.rows_skipped = rows_skipped
            run.rows_failed = rows_failed
            session.flush()
            if commit:
                session.commit()
    except Exception as exc:  # noqa: BLE001 - record failure then re-raise
        # The failed batch may have aborted the transaction; roll back, then
        # record the failure in a fresh run so it is always visible.
        session.rollback()
        failed_run = IngestionRun(
            source_name=source_name,
            source_file=str(path),
            status=IngestionStatus.FAILED,
            started_at=started_at,
            finished_at=_utcnow(),
            rows_read=rows_read,
            rows_inserted=rows_inserted,
            rows_skipped=rows_skipped,
            rows_failed=rows_failed,
            error_summary=str(exc)[:2000],
            details={"encoding": encoding},
        )
        session.add(failed_run)
        try:
            session.flush()
            if commit:
                session.commit()
        except Exception:  # pragma: no cover - best-effort failure recording
            session.rollback()
        raise IngestionError(str(exc), run_id=failed_run.id) from exc

    run.status = IngestionStatus.COMPLETED
    run.finished_at = _utcnow()
    run.rows_read = rows_read
    run.rows_inserted = rows_inserted
    run.rows_skipped = rows_skipped
    run.rows_failed = rows_failed
    run.details = {
        **(run.details or {}),
        "entities": entity_counts,
        "failures_sample": failures_sample,
    }

    _add_quality(
        session, run.id, "row_validation", DataQualitySeverity.WARNING,
        passed=(rows_failed == 0), affected_count=rows_failed,
        details={"failures_sample": failures_sample},
    )
    _add_quality(
        session, run.id, "rows_ingested", DataQualitySeverity.INFO,
        passed=True, affected_count=rows_inserted, details={"entities": entity_counts},
    )
    session.flush()
    if commit:
        session.commit()

    return IngestionSummary(
        run_id=run.id,
        status=run.status.value,
        rows_read=rows_read,
        rows_inserted=rows_inserted,
        rows_skipped=rows_skipped,
        rows_failed=rows_failed,
        error_summary=run.error_summary,
        details=run.details or {},
    )

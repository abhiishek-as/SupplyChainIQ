"""Integration tests for the historical DataCo ingestion pipeline."""

from __future__ import annotations

from sqlalchemy import func, select

import pytest

from app.db.models import (
    Customer,
    DataQualityResult,
    IngestionRun,
    Order,
    OrderItem,
    Product,
    Shipment,
)
from app.db.models.enums import IngestionStatus
from pipelines.ingestion.dataco import IngestionError, ingest_dataco
from tests.integration._support import make_row, write_csv


def _count(session, model) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def test_ingest_valid_records_and_entities(db_session, tmp_path):
    rows = [make_row(1001, 1), make_row(1001, 2), make_row(1002, 3)]
    path = write_csv(tmp_path / "dataco.csv", rows)

    summary = ingest_dataco(db_session, path, batch_size=2, commit=False)

    assert summary.status == "completed"
    assert summary.rows_read == 3
    assert summary.rows_inserted == 3
    assert summary.rows_failed == 0
    assert _count(db_session, Customer) == 1
    assert _count(db_session, Product) == 1
    assert _count(db_session, Order) == 2
    assert _count(db_session, OrderItem) == 3
    assert _count(db_session, Shipment) == 2


def test_ingestion_is_idempotent(db_session, tmp_path):
    rows = [make_row(2001, 1), make_row(2001, 2)]
    path = write_csv(tmp_path / "dataco.csv", rows)

    first = ingest_dataco(db_session, path, commit=False)
    second = ingest_dataco(db_session, path, commit=False)

    assert first.rows_inserted == 2
    assert second.rows_inserted == 0
    assert second.rows_skipped == 2
    assert _count(db_session, OrderItem) == 2


def test_latin1_csv_is_decoded(db_session, tmp_path):
    rows = [make_row(3001, 1, **{"Product Name": "Café Crème"})]
    path = write_csv(tmp_path / "latin1.csv", rows, encoding="latin-1")

    ingest_dataco(db_session, path, commit=False)

    product = db_session.scalar(select(Product).where(Product.source_product_id == 9001))
    assert product is not None
    assert product.name == "Café Crème"


def test_pii_columns_are_excluded(db_session, tmp_path):
    rows = [
        make_row(
            4001, 1,
            **{
                "Customer Email": "person@example.com",
                "Customer Password": "secret",
                "Customer Fname": "Ann",
            },
        )
    ]
    path = write_csv(tmp_path / "pii.csv", rows)

    ingest_dataco(db_session, path, commit=False)

    # PII never becomes a stored attribute/column.
    assert not hasattr(Customer, "email")
    assert not hasattr(Customer, "password")
    result = db_session.scalars(
        select(DataQualityResult)
        .where(DataQualityResult.check_name == "pii_columns_excluded")
        .order_by(DataQualityResult.id.desc())
    ).first()
    assert result is not None
    assert "Customer Email" in result.details["excluded_columns"]


def test_invalid_rows_are_counted_not_loaded(db_session, tmp_path):
    rows = [
        make_row(5001, 1),
        make_row(5002, 2, **{"order date (DateOrders)": "not-a-date"}),
    ]
    path = write_csv(tmp_path / "invalid.csv", rows)

    summary = ingest_dataco(db_session, path, commit=False)

    assert summary.rows_read == 2
    assert summary.rows_inserted == 1
    assert summary.rows_failed == 1
    assert _count(db_session, OrderItem) == 1


def test_batch_processing_handles_multiple_batches(db_session, tmp_path):
    rows = [make_row(6000 + i, i) for i in range(5)]
    path = write_csv(tmp_path / "batched.csv", rows)

    summary = ingest_dataco(db_session, path, batch_size=1, commit=False)

    assert summary.rows_read == 5
    assert summary.rows_inserted == 5
    assert _count(db_session, OrderItem) == 5


def test_failed_ingestion_is_recorded(db_session, tmp_path):
    # Missing required "Order Item Id" column.
    path = tmp_path / "broken.csv"
    path.write_text("Order Id,order date (DateOrders)\n1,2018-01-01 00:00\n", encoding="utf-8")

    with pytest.raises(IngestionError):
        ingest_dataco(db_session, path, commit=False)

    run = db_session.scalars(
        select(IngestionRun).order_by(IngestionRun.id.desc())
    ).first()
    assert run is not None
    assert run.status == IngestionStatus.FAILED
    assert "Missing required columns" in (run.error_summary or "")

    dq = db_session.scalars(
        select(DataQualityResult).where(
            DataQualityResult.ingestion_run_id == run.id,
            DataQualityResult.check_name == "required_columns_present",
        )
    ).first()
    assert dq is not None
    assert dq.passed is False

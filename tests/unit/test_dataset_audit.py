"""Unit tests for the Phase 1 dataset audit.

These tests use small, temporary CSV files created on the fly. They never
download or require the real dataset and never touch the network.
"""

from __future__ import annotations

import hashlib

import pandas as pd
import pytest

from pipelines.validation.audit import audit_file, audit_path


def _write_csv(path, rows, columns):
    pd.DataFrame(rows, columns=columns).to_csv(path, index=False)
    return path


@pytest.fixture()
def valid_csv(tmp_path):
    rows = [
        ["ORD-1", "Shipped", "2023-01-01", 100.0],
        ["ORD-2", "Delayed", "2023-02-15", 250.0],
        ["ORD-3", "Shipped", "2023-03-20", 500.0],
    ]
    return _write_csv(
        tmp_path / "orders.csv",
        rows,
        ["order_id", "status", "order_date", "amount"],
    )


def test_audit_processes_valid_csv(valid_csv):
    report = audit_file(valid_csv)
    assert report["file_name"] == "orders.csv"
    assert report["format"] == "csv"
    assert report["rows"] == 3
    assert report["columns"] == 4
    assert report["column_names"] == ["order_id", "status", "order_date", "amount"]


def test_row_and_column_counts(valid_csv):
    report = audit_file(valid_csv)
    assert report["rows"] == 3
    assert report["columns"] == 4
    assert len(report["column_details"]) == 4


def test_missing_values_detected(tmp_path):
    path = _write_csv(
        tmp_path / "missing.csv",
        [["A", 1.0], [None, 2.0], ["C", None]],
        ["name", "value"],
    )
    report = audit_file(path)
    assert report["missing_values"]["name"]["count"] == 1
    assert report["missing_values"]["value"]["count"] == 1
    assert report["missing_total"] == 2
    assert report["missing_values"]["name"]["percent"] == pytest.approx(33.3333, abs=1e-3)


def test_duplicate_records_detected(tmp_path):
    path = _write_csv(
        tmp_path / "dupes.csv",
        [["A", 1], ["A", 1], ["B", 2]],
        ["name", "value"],
    )
    report = audit_file(path)
    assert report["duplicate_rows"] == 1
    assert report["rows"] == 3


def test_empty_dataset_with_header_only(tmp_path):
    path = tmp_path / "empty.csv"
    pd.DataFrame(columns=["order_id", "status"]).to_csv(path, index=False)
    report = audit_file(path)
    assert report["rows"] == 0
    assert report["columns"] == 2
    assert report["duplicate_rows"] == 0
    assert report["identifier_candidates"] == []
    assert report["missing_total"] == 0


def test_missing_input_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        audit_file(tmp_path / "does_not_exist.csv")


def test_zero_byte_file_raises(tmp_path):
    path = tmp_path / "empty_file.csv"
    path.write_bytes(b"")
    with pytest.raises(ValueError):
        audit_file(path)


def test_unsupported_format_raises(tmp_path):
    path = tmp_path / "data.txt"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        audit_file(path)


def test_directory_passed_as_file_raises(tmp_path):
    with pytest.raises(ValueError):
        audit_file(tmp_path)


def test_date_columns_detected_and_range(valid_csv):
    report = audit_file(valid_csv)
    assert "order_date" in report["date_columns"]
    assert report["date_columns"]["order_date"]["min"].startswith("2023-01-01")
    assert report["date_columns"]["order_date"]["max"].startswith("2023-03-20")
    # Non-date columns must not be flagged as dates.
    assert "amount" not in report["date_columns"]


def test_identifier_candidates(valid_csv):
    report = audit_file(valid_csv)
    assert "order_id" in report["identifier_candidates"]
    assert "status" not in report["identifier_candidates"]


def test_status_values_reported(valid_csv):
    report = audit_file(valid_csv)
    assert "status" in report["status_columns"]
    assert report["status_columns"]["status"] == ["Delayed", "Shipped"]


def test_audit_does_not_modify_source(valid_csv):
    before = hashlib.sha256(valid_csv.read_bytes()).hexdigest()
    report = audit_file(valid_csv)
    after = hashlib.sha256(valid_csv.read_bytes()).hexdigest()
    assert before == after
    assert report["sha256"] == before


def test_audit_path_on_directory(tmp_path, valid_csv):
    # valid_csv already lives in tmp_path; add a second CSV.
    _write_csv(tmp_path / "more.csv", [["X", 1]], ["k", "v"])
    reports = audit_path(tmp_path)
    names = sorted(r["file_name"] for r in reports)
    assert names == ["more.csv", "orders.csv"]


def test_latin1_encoded_csv_is_decoded(tmp_path):
    # The real DataCo dataset is Latin-1 encoded; the audit must not fail on it.
    path = tmp_path / "latin1.csv"
    content = "name,city\nJosé,Lima\nAndré,Bogotá\n"
    path.write_bytes(content.encode("latin-1"))
    report = audit_file(path)
    assert report["encoding"] == "latin-1"
    assert report["rows"] == 2
    assert "name" in report["column_names"]

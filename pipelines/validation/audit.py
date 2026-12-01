"""Dataset audit utilities for SupplyChainIQ (Phase 1).

Pure, read-only inspection of tabular source files. This module is the
reusable core used both by the command-line tool (``scripts/audit_dataset.py``)
and by the unit tests. It never writes to, or otherwise modifies, the source
dataset.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd

# A column is treated as a date/time column only when at least this fraction of
# its non-null string values parse to a timestamp within a plausible range.
DATE_PARSE_THRESHOLD = 0.8
MIN_PLAUSIBLE_YEAR = 1900
MAX_PLAUSIBLE_YEAR = 2100

SUPPORTED_EXTENSIONS = {".csv"}


def file_sha256(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """Return the SHA-256 hex digest of a file without modifying it."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _try_parse_dates(series: pd.Series) -> pd.Series | None:
    """Attempt to parse a string-like series as timestamps.

    Returns the parsed series when the parse ratio and value range are
    plausible, otherwise ``None``. Never raises for unparseable input.
    """
    if pd.api.types.is_datetime64_any_dtype(series):
        return series

    if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
        return None

    non_null = series.dropna()
    if non_null.empty:
        return None

    sample = non_null.astype(str)
    parsed: pd.Series | None = None
    for kwargs in ({"format": "mixed"}, {}):
        try:
            parsed = pd.to_datetime(sample, errors="coerce", **kwargs)
            break
        except (TypeError, ValueError):
            parsed = None

    if parsed is None:
        return None

    valid = parsed[parsed.notna()]
    if valid.empty:
        return None

    parse_ratio = parsed.notna().mean()
    if parse_ratio < DATE_PARSE_THRESHOLD:
        return None

    years = valid.dt.year
    if years.min() < MIN_PLAUSIBLE_YEAR or years.max() > MAX_PLAUSIBLE_YEAR:
        return None

    return parsed


def _iso(value: Any) -> str | None:
    """Return an ISO-8601 string for a timestamp or ``None`` if missing."""
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).isoformat()


# Encodings tried in order. Real-world CSVs (e.g. DataCo) are often Latin-1
# rather than UTF-8; latin-1 never fails to decode, so it acts as a safe last
# resort while we still prefer a strict UTF-8 read when possible.
CANDIDATE_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1")


def _load_dataframe(path: Path) -> tuple[pd.DataFrame, str]:
    """Load a supported file into a DataFrame with clear error messages.

    Returns the DataFrame and the encoding that successfully decoded the file.
    """
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format '{suffix or '<none>'}'. "
            f"Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    if path.stat().st_size == 0:
        raise ValueError(f"File is empty (0 bytes): {path}")

    last_decode_error: UnicodeDecodeError | None = None
    for encoding in CANDIDATE_ENCODINGS:
        try:
            return pd.read_csv(path, low_memory=False, encoding=encoding), encoding
        except UnicodeDecodeError as exc:
            last_decode_error = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise ValueError(f"File contains no parseable data: {path}") from exc
        except pd.errors.ParserError as exc:
            raise ValueError(f"File could not be parsed as CSV: {path} ({exc})") from exc

    raise ValueError(
        f"File could not be decoded with any supported encoding "
        f"{CANDIDATE_ENCODINGS}: {path} ({last_decode_error})"
    )


def audit_file(path: str | Path) -> dict[str, Any]:
    """Audit a single dataset file and return a structured report.

    Raises:
        FileNotFoundError: if the path does not exist.
        ValueError: if the path is not a file, has an unsupported format, or
            cannot be parsed.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Input path is not a file: {file_path}")

    dataframe, encoding = _load_dataframe(file_path)
    row_count = int(len(dataframe))
    column_count = int(dataframe.shape[1])

    missing_values: dict[str, dict[str, Any]] = {}
    date_columns: dict[str, dict[str, str | None]] = {}
    status_columns: dict[str, list[str]] = {}
    column_details: list[dict[str, Any]] = []

    for column in dataframe.columns:
        series = dataframe[column]
        missing_count = int(series.isna().sum())
        missing_pct = round((missing_count / row_count) * 100, 4) if row_count else 0.0

        parsed_dates = _try_parse_dates(series)
        is_date = parsed_dates is not None
        date_min = date_max = None
        if is_date:
            valid_dates = parsed_dates[parsed_dates.notna()]
            if not valid_dates.empty:
                date_min = _iso(valid_dates.min())
                date_max = _iso(valid_dates.max())
            date_columns[str(column)] = {"min": date_min, "max": date_max}

        missing_values[str(column)] = {"count": missing_count, "percent": missing_pct}

        lowered = str(column).lower()
        if "status" in lowered:
            unique_status = (
                sorted(series.dropna().astype(str).unique().tolist()) if row_count else []
            )
            status_columns[str(column)] = unique_status[:100]

        column_details.append(
            {
                "name": str(column),
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_percent": missing_pct,
                "unique_count": int(series.nunique(dropna=True)),
                "is_date": is_date,
                "date_min": date_min,
                "date_max": date_max,
            }
        )

    identifier_candidates: list[str] = []
    if row_count > 0:
        for column in dataframe.columns:
            series = dataframe[column]
            if series.isna().any():
                continue
            if int(series.nunique(dropna=False)) == row_count:
                identifier_candidates.append(str(column))

    return {
        "file": str(file_path),
        "file_name": file_path.name,
        "format": file_path.suffix.lower().lstrip("."),
        "encoding": encoding,
        "size_bytes": int(file_path.stat().st_size),
        "sha256": file_sha256(file_path),
        "rows": row_count,
        "columns": column_count,
        "column_names": [str(c) for c in dataframe.columns],
        "dtypes": {str(c): str(dataframe[c].dtype) for c in dataframe.columns},
        "missing_values": missing_values,
        "missing_total": int(dataframe.isna().sum().sum()),
        "duplicate_rows": int(dataframe.duplicated().sum()),
        "identifier_candidates": identifier_candidates,
        "date_columns": date_columns,
        "status_columns": status_columns,
        "column_details": column_details,
    }


def audit_path(path: str | Path) -> list[dict[str, Any]]:
    """Audit a single file or every supported file in a directory.

    Returns a list of per-file reports (a directory yields one entry per
    supported file, sorted by name).
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Input path not found: {target}")

    if target.is_file():
        return [audit_file(target)]

    if not target.is_dir():
        raise ValueError(f"Input path is neither a file nor a directory: {target}")

    reports: list[dict[str, Any]] = []
    for child in sorted(target.iterdir()):
        if child.is_file() and child.suffix.lower() in SUPPORTED_EXTENSIONS:
            reports.append(audit_file(child))
    return reports

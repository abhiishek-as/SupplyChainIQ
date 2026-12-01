"""Command-line dataset audit for SupplyChainIQ (Phase 1).

Usage (PowerShell, from the repository root):

    python scripts/audit_dataset.py data/raw
    python scripts/audit_dataset.py data/raw --json data/raw/audit_report.json

The command prints a human-readable summary for every CSV file it inspects and
optionally writes the full structured report as JSON. It is read-only and never
alters the source dataset.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as a plain script from anywhere by adding the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipelines.validation.audit import audit_path  # noqa: E402


def _format_report(report: dict) -> str:
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append(f"File: {report['file_name']}  (format: {report['format']}, encoding: {report['encoding']})")
    lines.append(f"Size: {report['size_bytes']:,} bytes   SHA-256: {report['sha256'][:16]}...")
    lines.append(f"Rows: {report['rows']:,}   Columns: {report['columns']}")
    lines.append(f"Duplicate rows: {report['duplicate_rows']:,}")
    lines.append(f"Total missing cells: {report['missing_total']:,}")

    lines.append("")
    lines.append("Columns, types, missing values and uniques:")
    lines.append(f"  {'column':<38} {'dtype':<12} {'missing':>9} {'missing%':>9} {'unique':>8}")
    for detail in report["column_details"]:
        lines.append(
            f"  {detail['name'][:37]:<38} {detail['dtype']:<12} "
            f"{detail['missing_count']:>9,} {detail['missing_percent']:>8.2f}% "
            f"{detail['unique_count']:>8,}"
        )

    lines.append("")
    lines.append(
        "Unique identifier candidates (no nulls, all values unique): "
        f"{report['identifier_candidates'] or 'none'}"
    )

    lines.append("")
    if report["date_columns"]:
        lines.append("Date/timestamp columns and ranges:")
        for name, rng in report["date_columns"].items():
            lines.append(f"  {name}: {rng['min']}  ->  {rng['max']}")
    else:
        lines.append("Date/timestamp columns: none detected")

    lines.append("")
    if report["status_columns"]:
        lines.append("Status columns and unique values:")
        for name, values in report["status_columns"].items():
            lines.append(f"  {name}: {values}")
    else:
        lines.append("Status columns: none detected")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit supply-chain dataset files (read-only).")
    parser.add_argument("path", help="Path to a CSV file or a directory containing CSV files.")
    parser.add_argument(
        "--json",
        dest="json_out",
        default=None,
        help="Optional path to write the full structured report as JSON.",
    )
    args = parser.parse_args(argv)

    try:
        reports = audit_path(args.path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not reports:
        print(f"ERROR: No supported dataset files found at: {args.path}", file=sys.stderr)
        return 1

    for report in reports:
        print(_format_report(report))
        print()

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(reports, indent=2), encoding="utf-8")
        print(f"Wrote structured report to: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

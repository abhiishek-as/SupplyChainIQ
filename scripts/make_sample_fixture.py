"""Regenerate the small, license-permitted sample fixture from the raw dataset.

The DataCo Smart Supply Chain dataset is licensed CC BY 4.0, which permits
redistribution with attribution. Keeping a small subset under ``data/sample``
lets tests and demos run without the full ~96 MB file while remaining faithful
to the real schema.

Clearly sensitive-looking columns (names, email, masked password key, street
and zip codes) are dropped from the committed fixture. Ingested analytical
tables should likewise exclude them.

Usage (PowerShell, repository root):

    python scripts/make_sample_fixture.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = REPO_ROOT / "data" / "raw" / "DataCoSupplyChainDataset.csv"
SAMPLE_PATH = REPO_ROOT / "data" / "sample" / "DataCoSupplyChain_sample.csv"
SAMPLE_ROWS = 150
SOURCE_ENCODING = "latin-1"

# Columns withheld from the committed fixture for data-minimisation reasons.
DROPPED_COLUMNS = [
    "Customer Email",
    "Customer Password",
    "Customer Fname",
    "Customer Lname",
    "Customer Street",
    "Customer Zipcode",
    "Order Zipcode",
]


def main() -> int:
    if not RAW_PATH.exists():
        print(
            f"Raw dataset not found at {RAW_PATH}.\n"
            "Download it first (see docs/data_audit.md for the official link).",
            file=sys.stderr,
        )
        return 1

    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(RAW_PATH, low_memory=False, encoding=SOURCE_ENCODING)
    sample = frame.head(SAMPLE_ROWS).drop(columns=[c for c in DROPPED_COLUMNS if c in frame.columns])
    sample.to_csv(SAMPLE_PATH, index=False, encoding="utf-8")
    print(
        f"Wrote {len(sample)} rows x {sample.shape[1]} columns to {SAMPLE_PATH} "
        f"(dropped {len(DROPPED_COLUMNS)} PII-like columns)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

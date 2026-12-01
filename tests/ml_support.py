"""Synthetic training-frame helper for Phase 5 tests (not collected)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.features.delay import finalize_frame


def make_synthetic_training_frame(n: int = 240, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base = pd.Timestamp("2020-01-01", tz="UTC")
    rows = []
    for i in range(n):
        scheduled = int(rng.integers(0, 7))
        is_late = int(rng.random() < (0.1 + 0.12 * scheduled))
        rows.append(
            {
                "shipment_id": i + 1,
                "order_id": i + 1,
                "order_datetime": base + pd.Timedelta(hours=8 * i),
                "scheduled_days": scheduled,
                "order_item_count": int(rng.integers(1, 5)),
                "total_quantity": int(rng.integers(1, 5)),
                "order_value": float(rng.uniform(10, 1000)),
                "shipping_mode": str(
                    rng.choice(["Standard Class", "First Class", "Second Class", "Same Day"])
                ),
                "market": str(rng.choice(["Europe", "LATAM", "Pacific Asia", "Africa", "USCA"])),
                "order_region": str(
                    rng.choice(["Western Europe", "South America", "Southeast Asia", "Oceania"])
                ),
                "order_country": str(
                    rng.choice(["France", "Brazil", "Indonesia", "India", "Australia"])
                ),
                "product_category": str(rng.choice(["Fishing", "Cleats", "Electronics", "Apparel"])),
                "customer_segment": str(
                    rng.choice(["Consumer", "Corporate", "Home Office"])
                ),
                "payment_type": str(rng.choice(["DEBIT", "TRANSFER", "PAYMENT", "CASH"])),
                "is_late": is_late,
            }
        )
    return finalize_frame(pd.DataFrame(rows))

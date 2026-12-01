# SupplyChainIQ — Delay Prediction (Phase 5)

**Status:** Phase 5 deliverable
**Code:** `ml/features/delay.py`, `ml/training/train.py`, `app/services/prediction.py`, `app/api/routes/predictions.py`
**Model version:** `delay-model-v1` · **Artifact:** `ml/artifacts/delay_model.joblib` (git-ignored)
**Metadata:** `ml/artifacts/delay_model_metadata.json`

---

## 1. Prediction question and point

> "At the time an **order is placed**, what is the probability that its shipment
> will be delivered later than scheduled?"

Prediction point: **order placement**. Only information available then is used.
No in-transit events, actual durations, or final statuses are inputs.

## 2. Target and cancelled-shipment handling

- `is_late = 1` when the final **Delivery Status** is `Late delivery`; `0` for
  `Shipping on time` / `Advance shipping`.
- The Phase 1 audit verified `Late delivery` ⇔ `actual_days > scheduled_days`
  exactly (0 disagreements), so the label is defensible.
- **Canceled shipments are excluded** (`Shipping canceled`, and any
  `order_status = CANCELED`): they have no delivery outcome. In the ingested DB
  there are 2,855 canceled shipments; **62,897** valid rows remain.
- `Late_delivery_risk` (the DataCo label) is **never** used as an input feature.

## 3. Feature availability and leakage

Available at order placement (15 features):

- **Numeric:** `scheduled_days`, `order_item_count`, `total_quantity`,
  `order_value`, `order_month`, `order_weekday`, `order_hour`, `order_quarter`.
- **Categorical:** `shipping_mode`, `market`, `order_region`, `order_country`,
  `product_category`, `customer_segment`, `payment_type`.

`product_category` uses a single deterministic rule in **both** training and
inference: the category of the **lowest `OrderItem.id`** whose product has a
non-null category (never unordered ORM iteration). A regression test with a
multi-category order asserts training and API inference produce the same value.

Excluded (post-outcome / prediction-time-unavailable; enforced in
`LEAKAGE_COLUMNS` and a leakage test):
`delivery_status`, `actual_days`, `actual_delivery_at`, `late_delivery_risk`,
`current_status`, `expected_delivery_at`, `shipping date`, `order_status`.

## 4. Time-aware split (no random-split leakage)

Chronological split by `order_datetime` (70% / 15% / 15%):

| Split | Rows | Date range | Late rate |
|---|---|---|---|
| train | 44,027 | 2015-01-01 → 2017-03-16 | 57.3% |
| validation | 9,434 | 2017-03-16 → 2017-09-05 | 57.0% |
| test | 9,436 | 2017-09-05 → 2018-01-31 | 57.5% |

Model selection uses the **validation** split; metrics are reported on the
untouched **test** split.

## 5. Models and held-out results

Baseline: logistic regression (class-balanced). Candidate: random forest
(class-balanced subsample, 300 trees, `min_samples_leaf=5`).

| Model | Split | Precision | Recall | F1 | ROC-AUC | PR-AUC | Brier |
|---|---|---|---|---|---|---|---|
| Logistic regression | validation | 0.8835 | 0.5387 | 0.6693 | 0.7503 | 0.8389 | 0.1915 |
| Logistic regression | test | 0.8891 | 0.5377 | 0.6701 | 0.7526 | 0.8415 | 0.1898 |
| **Random forest** | validation | 0.8925 | 0.5896 | 0.7101 | 0.7790 | 0.8564 | 0.1782 |
| **Random forest** | **test** | **0.8975** | **0.5870** | **0.7098** | **0.7789** | **0.8587** | **0.1778** |

- **Chosen model: random forest** (higher validation ROC-AUC / F1).
- Reported metrics are **held-out test** metrics; accuracy is not used.
- **Threshold 0.5** gives high precision but only ~59% recall — many late
  shipments are missed. A lower threshold trades precision for recall; this is a
  documented trade-off, not a hidden default.
- **Calibration:** Brier score (0.1778) and reliability bins are stored in the
  metadata under `chosen_model_test.calibration_bins`. Random-forest
  probabilities are model estimates and are **not** guaranteed calibrated.

Class balance: 57.3% late / 42.7% not late (mild imbalance, handled with
`class_weight`).

## 6. Artifact and reproducibility

- `python -m ml.training.train` rebuilds the feature frame from PostgreSQL, trains
  both models, selects on validation, evaluates on test, and writes the artifact
  + metadata.
- Deterministic `seed=42`; pinned dependencies (`scikit-learn==1.9.1`,
  `joblib==1.6.0`, pandas/numpy).
- Metadata records the feature list, target definition, excluded leakage columns,
  split cutoffs and class balance, per-model validation/test metrics, calibration
  bins, library versions, seed, artifact SHA-256, and limitations.
- It also records exact estimator and preprocessing hyperparameters under
  `model_config`: logistic-regression and random-forest parameters (including
  class weights), numeric imputer/scaler settings, and the OneHotEncoder
  configuration (`handle_unknown`, `min_frequency`, `sparse_output`).
  `python -m ml.training.train --metadata-only` refreshes metadata for an
  existing artifact **without retraining**.
- Current artifact: `delay_model.joblib`, SHA-256
  `65424680de2ad4da8b6b1c7767768089ed0253ca56c58911a34a4122f34c9ae7`
  (artifact is generated locally and git-ignored, not committed).

## 7. Prediction service and API

- `app/services/prediction.py` loads the artifact lazily, builds the same
  pre-outcome feature row, and returns a probability plus a thresholded decision.
- `POST /api/v1/predictions/delay` body `{"shipment_id": <id>}` →
  `{label: "model_prediction", predicted_delay, delay_probability, threshold,
  model_version, prediction_time, features_used, observed}`.
  - `observed` is the historical outcome (if any) and is explicitly separate from
    the prediction.
  - `404` unknown shipment; `422` canceled/ineligible; `503` model unavailable.
- `GET /api/v1/model/info` → availability, version, prediction point, target,
  feature list, held-out metrics and limitations.
- Input is validated with Pydantic; no customer PII is used or returned.

## 8. Independence from rule-based monitoring

The Phase 4 monitoring/risk pipeline does **not** import the ML model. If the
artifact is missing, `POST /predictions/delay` returns `503` while
`scripts/run_monitoring.py` and the rule-based risk/alerts endpoints keep working.
Predictions are always labelled as model estimates, never as observed delays.

## 9. Limitations

- Trained on the public DataCo dataset (2015–2018, synthetic/anonymised); it may
  not generalize to a real company.
- No in-transit progress features exist in the source, so this is an
  order-time risk estimate only.
- Probabilities may be uncalibrated; use the reported Brier/calibration data and
  threshold trade-off.
- Geography/category features are proxies; some categories are grouped as
  infrequent during one-hot encoding.
- No supplier/warehouse/inventory features (no such data in the source).

## 10. Retraining

```powershell
docker compose up -d db
python -m alembic upgrade head
python -m ml.training.train
# optional: --artifact, --metadata, --seed, --candidate-estimators, --min-frequency
```

Bump `MODEL_VERSION` in `ml/features/delay.py` whenever the target or feature set
changes.

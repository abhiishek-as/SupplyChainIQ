"""Reproducible delay-model training and evaluation (Phase 5).

Baseline: logistic regression. Candidate: random forest. Evaluation uses a
chronological (time-aware) train/validation/test split by ``order_datetime`` to
avoid future leakage. Metrics: precision, recall, F1, ROC-AUC, PR-AUC, Brier
score, confusion matrix and calibration bins (never accuracy alone).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.features.delay import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    LEAKAGE_COLUMNS,
    MODEL_VERSION,
    NUMERIC_FEATURES,
    PREDICTION_POINT,
    TARGET_COLUMN,
    TARGET_DEFINITION,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def build_preprocessor(min_frequency: int = 50) -> ColumnTransformer:
    numeric = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="constant", fill_value="MISSING")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist",
                    min_frequency=min_frequency,
                    sparse_output=True,
                ),
            ),
        ]
    )
    return ColumnTransformer(
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", categorical, CATEGORICAL_FEATURES),
        ]
    )


def build_baseline(*, random_state: int = 42, min_frequency: int = 50) -> Pipeline:
    return Pipeline(
        [
            ("preprocess", build_preprocessor(min_frequency)),
            (
                "clf",
                LogisticRegression(
                    max_iter=1000, class_weight="balanced", random_state=random_state
                ),
            ),
        ]
    )


def build_candidate(
    *, random_state: int = 42, n_estimators: int = 300, min_frequency: int = 50
) -> Pipeline:
    return Pipeline(
        [
            ("preprocess", build_preprocessor(min_frequency)),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=n_estimators,
                    min_samples_leaf=5,
                    class_weight="balanced_subsample",
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )


def _json_safe(value):
    """Recursively convert a value into JSON-serializable primitives."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return str(value)


def _pipeline_preprocessing(pipeline: Pipeline) -> dict:
    """Describe the fitted preprocessing configuration exactly as used."""
    pre = pipeline.named_steps["preprocess"]
    transformers = pre.named_transformers_
    numeric = transformers["num"]
    categorical = transformers["cat"]
    return {
        "numeric_columns": list(NUMERIC_FEATURES),
        "categorical_columns": list(CATEGORICAL_FEATURES),
        "numeric": {
            "imputer": _json_safe(numeric.named_steps["imputer"].get_params()),
            "scaler": _json_safe(numeric.named_steps["scaler"].get_params()),
        },
        "categorical": {
            "imputer": _json_safe(categorical.named_steps["imputer"].get_params()),
            "onehot": _json_safe(categorical.named_steps["onehot"].get_params()),
        },
    }


def _model_config(
    *,
    baseline_clf,
    candidate_clf,
    preprocessing: dict,
    chosen_model: str,
    seed: int,
    threshold: float,
) -> dict:
    return {
        "chosen_model": chosen_model,
        "seed": seed,
        "threshold": threshold,
        "preprocessing": preprocessing,
        "logistic_regression": {
            "estimator": type(baseline_clf).__name__,
            "params": _json_safe(baseline_clf.get_params()),
        },
        "random_forest": {
            "estimator": type(candidate_clf).__name__,
            "params": _json_safe(candidate_clf.get_params()),
        },
    }


def _class_balance(y: pd.Series) -> dict:
    y = np.asarray(y).astype(int)
    return {
        "n": int(len(y)),
        "positives": int(y.sum()),
        "prevalence": float(y.mean()) if len(y) else None,
    }


def time_split(
    df: pd.DataFrame,
    *,
    train_fraction: float = 0.7,
    validation_fraction: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Chronological split by order_datetime (no future rows in earlier splits)."""
    if not (0 < train_fraction < 1 and 0 < validation_fraction < 1):
        raise ValueError("split fractions must be between 0 and 1")
    if train_fraction + validation_fraction >= 1:
        raise ValueError("train_fraction + validation_fraction must be < 1")
    if len(df) < 30:
        raise ValueError("at least 30 rows are required for a time-based split")
    for column in ("order_datetime", "shipment_id", TARGET_COLUMN):
        if column not in df.columns:
            raise ValueError(f"training frame missing required column: {column}")

    ordered = df.sort_values(
        ["order_datetime", "shipment_id"], kind="mergesort"
    ).reset_index(drop=True)
    n = len(ordered)
    n_train = int(n * train_fraction)
    n_val = int(n * validation_fraction)
    train = ordered.iloc[:n_train].copy()
    validation = ordered.iloc[n_train : n_train + n_val].copy()
    test = ordered.iloc[n_train + n_val :].copy()
    if min(len(train), len(validation), len(test)) == 0:
        raise ValueError("time split produced an empty train/validation/test partition")

    def _dt(value) -> str:
        return pd.Timestamp(value).isoformat()

    meta = {
        "n_train": len(train),
        "n_validation": len(validation),
        "n_test": len(test),
        "train_start": _dt(train["order_datetime"].min()),
        "train_end": _dt(train["order_datetime"].max()),
        "validation_start": _dt(validation["order_datetime"].min()),
        "validation_end": _dt(validation["order_datetime"].max()),
        "test_start": _dt(test["order_datetime"].min()),
        "test_end": _dt(test["order_datetime"].max()),
        "class_balance": {
            "train": _class_balance(train[TARGET_COLUMN]),
            "validation": _class_balance(validation[TARGET_COLUMN]),
            "test": _class_balance(test[TARGET_COLUMN]),
        },
    }
    return train, validation, test, meta


def _calibration_bins(y_true, probabilities, n_bins: int = 10) -> list[dict]:
    y_true = np.asarray(y_true).astype(int)
    probabilities = np.asarray(probabilities)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    indices = np.clip(np.digitize(probabilities, edges) - 1, 0, n_bins - 1)
    bins: list[dict] = []
    for index in range(n_bins):
        mask = indices == index
        if not mask.any():
            continue
        bins.append(
            {
                "range": [round(float(edges[index]), 2), round(float(edges[index + 1]), 2)],
                "count": int(mask.sum()),
                "mean_predicted": round(float(probabilities[mask].mean()), 4),
                "observed_rate": round(float(y_true[mask].mean()), 4),
            }
        )
    return bins


def evaluate_model(model, X, y, threshold: float = 0.5) -> dict:
    """Compute held-out metrics for a fitted classifier (probability output)."""
    y = np.asarray(y).astype(int)
    probabilities = np.asarray(model.predict_proba(X))[:, 1]
    predictions = (probabilities >= threshold).astype(int)
    metrics = {
        "n": int(len(y)),
        "positives": int(y.sum()),
        "prevalence": float(y.mean()) if len(y) else None,
        "threshold": threshold,
        "precision": float(precision_score(y, predictions, zero_division=0)),
        "recall": float(recall_score(y, predictions, zero_division=0)),
        "f1": float(f1_score(y, predictions, zero_division=0)),
        "confusion_matrix": confusion_matrix(y, predictions, labels=[0, 1]).tolist(),
        "roc_auc": None,
        "pr_auc": None,
        "brier": None,
        "calibration_bins": [],
    }
    if len(np.unique(y)) > 1:
        metrics["roc_auc"] = float(roc_auc_score(y, probabilities))
        metrics["pr_auc"] = float(average_precision_score(y, probabilities))
        metrics["brier"] = float(brier_score_loss(y, probabilities))
        metrics["calibration_bins"] = _calibration_bins(y, probabilities)
    return metrics


def _selection_score(metrics: dict) -> tuple[float, float]:
    roc = metrics["roc_auc"] if metrics["roc_auc"] is not None else -1.0
    return (roc, metrics["f1"])


def train_and_evaluate(
    df: pd.DataFrame,
    *,
    artifact_path: str | Path,
    metadata_path: str | Path,
    seed: int = 42,
    candidate_estimators: int = 300,
    min_frequency: int = 50,
    threshold: float = 0.5,
) -> dict:
    """Train baseline + candidate, select on validation, evaluate on test, save."""
    missing = [
        column
        for column in (*FEATURE_COLUMNS, TARGET_COLUMN, "order_datetime", "shipment_id")
        if column not in df.columns
    ]
    if missing:
        raise ValueError(f"training frame missing columns: {missing}")

    train, validation, test, split_meta = time_split(df)
    X_train, y_train = train[FEATURE_COLUMNS], train[TARGET_COLUMN].astype(int)
    X_val, y_val = validation[FEATURE_COLUMNS], validation[TARGET_COLUMN].astype(int)
    X_test, y_test = test[FEATURE_COLUMNS], test[TARGET_COLUMN].astype(int)

    baseline = build_baseline(random_state=seed, min_frequency=min_frequency)
    baseline.fit(X_train, y_train)
    candidate = build_candidate(
        random_state=seed, n_estimators=candidate_estimators, min_frequency=min_frequency
    )
    candidate.fit(X_train, y_train)

    baseline_val = evaluate_model(baseline, X_val, y_val, threshold)
    candidate_val = evaluate_model(candidate, X_val, y_val, threshold)

    if _selection_score(candidate_val) >= _selection_score(baseline_val):
        chosen_name, chosen, other_name = "random_forest", candidate, "logistic_regression"
    else:
        chosen_name, chosen, other_name = "logistic_regression", baseline, "random_forest"

    baseline_test = evaluate_model(baseline, X_test, y_test, threshold)
    candidate_test = evaluate_model(candidate, X_test, y_test, threshold)
    chosen_val = baseline_val if chosen is baseline else candidate_val
    chosen_test = baseline_test if chosen is baseline else candidate_test

    model_config = _model_config(
        baseline_clf=baseline.named_steps["clf"],
        candidate_clf=candidate.named_steps["clf"],
        preprocessing=_pipeline_preprocessing(chosen),
        chosen_model=chosen_name,
        seed=seed,
        threshold=threshold,
    )

    artifact_path = _resolve(artifact_path)
    metadata_path = _resolve(metadata_path)
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(chosen, artifact_path)
    artifact_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "prediction_point": PREDICTION_POINT,
        "target": TARGET_DEFINITION,
        "target_column": TARGET_COLUMN,
        "features": FEATURE_COLUMNS,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_leakage_columns": sorted(LEAKAGE_COLUMNS),
        "dataset": {
            "rows": int(len(df)),
            "positive_rate": float(df[TARGET_COLUMN].mean()),
            "scope": "historical, non-canceled DataCo shipments with a valid delivery outcome",
        },
        "split": {
            "strategy": "chronological by order_datetime: train/validation/test",
            **split_meta,
        },
        "candidate_models": {
            "logistic_regression": {"validation": baseline_val, "test": baseline_test},
            "random_forest": {"validation": candidate_val, "test": candidate_test},
        },
        "chosen_model": chosen_name,
        "other_model": other_name,
        "chosen_model_validation": chosen_val,
        "chosen_model_test": chosen_test,
        "model_config": model_config,
        "threshold": threshold,
        "seed": seed,
        "library_versions": {
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "limitations": (
            "Trained on the public DataCo dataset (2015-2018); performance may not "
            "generalize to a real company. Probabilities are model estimates that may "
            "be uncalibrated; Brier score and calibration bins are reported on held-out data."
        ),
        "artifact_path": str(artifact_path),
        "artifact_sha256": artifact_sha,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def refresh_metadata(
    artifact_path: str | Path, metadata_path: str | Path
) -> dict:
    """Rewrite metadata for an existing artifact without retraining.

    The saved pipeline is inspected for its exact estimator and preprocessing
    configuration; the counterpart model configuration is reconstructed from the
    same training parameters (seed and observed one-hot ``min_frequency``).
    """
    artifact_path = _resolve(artifact_path)
    metadata_path = _resolve(metadata_path)
    if not artifact_path.exists():
        raise FileNotFoundError(f"Artifact not found: {artifact_path}")
    if not metadata_path.exists():
        raise FileNotFoundError(f"Metadata not found: {metadata_path}")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    pipeline = joblib.load(artifact_path)
    clf = pipeline.named_steps["clf"]
    preprocessing = _pipeline_preprocessing(pipeline)
    onehot = (
        pipeline.named_steps["preprocess"]
        .named_transformers_["cat"]
        .named_steps["onehot"]
    )
    min_frequency = onehot.get_params().get("min_frequency")
    seed = int(metadata.get("seed", 42))
    threshold = float(metadata.get("threshold", 0.5))

    if isinstance(clf, RandomForestClassifier):
        chosen_model = "random_forest"
        candidate_clf = clf
        baseline_clf = build_baseline(
            random_state=seed, min_frequency=min_frequency
        ).named_steps["clf"]
    else:
        chosen_model = "logistic_regression"
        baseline_clf = clf
        candidate_clf = build_candidate(
            random_state=seed, min_frequency=min_frequency
        ).named_steps["clf"]

    metadata["model_config"] = _model_config(
        baseline_clf=baseline_clf,
        candidate_clf=candidate_clf,
        preprocessing=preprocessing,
        chosen_model=chosen_model,
        seed=seed,
        threshold=threshold,
    )
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    from app.core.config import get_settings
    from app.db.session import get_sessionmaker
    from ml.features.delay import build_training_frame

    settings = get_settings()
    parser = argparse.ArgumentParser(description="Train the Phase 5 delay-prediction model.")
    parser.add_argument("--artifact", default=settings.model_path)
    parser.add_argument("--metadata", default=settings.model_metadata_path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--candidate-estimators", type=int, default=300)
    parser.add_argument("--min-frequency", type=int, default=50)
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Rewrite metadata for the existing artifact without retraining.",
    )
    args = parser.parse_args(argv)

    if args.metadata_only:
        refresh_metadata(args.artifact, args.metadata)
        print("Metadata refreshed for the existing artifact (no retraining).")
        return 0

    session = get_sessionmaker()()
    try:
        frame = build_training_frame(session)
    finally:
        session.close()

    if frame.empty:
        print("ERROR: no eligible historical shipments found; run ingestion first.", file=sys.stderr)
        return 1

    metadata = train_and_evaluate(
        frame,
        artifact_path=args.artifact,
        metadata_path=args.metadata,
        seed=args.seed,
        candidate_estimators=args.candidate_estimators,
        min_frequency=args.min_frequency,
    )
    chosen = metadata["chosen_model"]
    metrics = metadata["chosen_model_test"]
    print("Training complete")
    print(f"  rows               : {metadata['dataset']['rows']}")
    print(f"  positive_rate      : {metadata['dataset']['positive_rate']:.4f}")
    print(f"  chosen_model       : {chosen}")
    print(f"  test precision     : {metrics['precision']:.4f}")
    print(f"  test recall        : {metrics['recall']:.4f}")
    print(f"  test f1            : {metrics['f1']:.4f}")
    print(f"  test roc_auc       : {metrics['roc_auc']}")
    print(f"  test pr_auc        : {metrics['pr_auc']}")
    print(f"  test brier         : {metrics['brier']}")
    print(f"  artifact           : {metadata['artifact_path']}")
    print(f"  metadata           : {_resolve(args.metadata)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

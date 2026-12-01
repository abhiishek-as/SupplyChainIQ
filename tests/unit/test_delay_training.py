"""Unit tests for time-aware training and evaluation."""

from __future__ import annotations

import json

import joblib

from ml.features.delay import FEATURE_COLUMNS, LEAKAGE_COLUMNS
from ml.training.train import time_split, train_and_evaluate
from tests.ml_support import make_synthetic_training_frame


def test_time_split_is_chronological_and_complete():
    frame = make_synthetic_training_frame(200, seed=3)
    train, validation, test, meta = time_split(frame)
    assert len(train) + len(validation) + len(test) == len(frame)
    assert train["order_datetime"].max() <= validation["order_datetime"].min()
    assert validation["order_datetime"].max() <= test["order_datetime"].min()
    assert meta["n_train"] == len(train)
    assert meta["n_validation"] == len(validation)
    assert meta["n_test"] == len(test)


def test_train_and_evaluate_saves_artifact_and_metadata(tmp_path):
    frame = make_synthetic_training_frame(240, seed=11)
    artifact = tmp_path / "model.joblib"
    metadata_path = tmp_path / "metadata.json"

    metadata = train_and_evaluate(
        frame,
        artifact_path=artifact,
        metadata_path=metadata_path,
        seed=11,
        candidate_estimators=15,
        min_frequency=2,
    )

    assert artifact.exists() and metadata_path.exists()
    assert metadata["chosen_model"] in {"logistic_regression", "random_forest"}
    assert metadata["features"] == FEATURE_COLUMNS
    assert set(metadata["excluded_leakage_columns"]) == set(LEAKAGE_COLUMNS)

    test_metrics = metadata["chosen_model_test"]
    for key in (
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "pr_auc",
        "brier",
        "confusion_matrix",
        "calibration_bins",
        "prevalence",
    ):
        assert key in test_metrics
    assert "accuracy" not in test_metrics
    assert test_metrics["n"] > 0

    model = joblib.load(artifact)
    probabilities = model.predict_proba(frame[FEATURE_COLUMNS].head(2))
    assert probabilities.shape == (2, 2)

    saved = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert saved["model_version"] == "delay-model-v1"
    assert saved["target_column"] == "is_late"
    assert saved["prediction_point"] == "order_placement"

    config = metadata["model_config"]
    assert config["chosen_model"] == metadata["chosen_model"]
    assert config["seed"] == 11
    assert config["threshold"] == 0.5
    assert config["preprocessing"]["categorical"]["onehot"]["min_frequency"] == 2
    assert config["random_forest"]["params"]["n_estimators"] == 15
    assert config["random_forest"]["params"]["class_weight"] == "balanced_subsample"
    assert config["random_forest"]["params"]["random_state"] == 11
    assert config["logistic_regression"]["params"]["class_weight"] == "balanced"
    assert config["logistic_regression"]["params"]["max_iter"] == 1000

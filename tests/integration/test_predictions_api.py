"""Integration tests for the delay-prediction service and API."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.config import get_settings
from app.db.models import Order, OrderItem, Product, Shipment
from app.db.models.enums import DataOrigin, ShipmentStatus
from app.services import prediction as prediction_service
from app.services.monitoring import MonitoringConfig, run_monitoring
from ml.features.delay import FEATURE_COLUMNS, LEAKAGE_COLUMNS, build_training_frame
from ml.training.train import train_and_evaluate
from tests.integration._support import ensure_simulated_customer_product, make_shipment
from tests.ml_support import make_synthetic_training_frame

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def trained_artifact(tmp_path, monkeypatch):
    frame = make_synthetic_training_frame(240, seed=11)
    artifact = tmp_path / "model.joblib"
    metadata = tmp_path / "metadata.json"
    train_and_evaluate(
        frame,
        artifact_path=artifact,
        metadata_path=metadata,
        seed=11,
        candidate_estimators=15,
        min_frequency=2,
    )
    monkeypatch.setenv("MODEL_PATH", str(artifact))
    monkeypatch.setenv("MODEL_METADATA_PATH", str(metadata))
    get_settings.cache_clear()
    prediction_service.clear_model_cache()
    yield artifact, metadata
    get_settings.cache_clear()
    prediction_service.clear_model_cache()


@pytest.fixture()
def missing_model(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "absent.joblib"))
    monkeypatch.setenv("MODEL_METADATA_PATH", str(tmp_path / "absent.json"))
    get_settings.cache_clear()
    prediction_service.clear_model_cache()
    yield
    get_settings.cache_clear()
    prediction_service.clear_model_cache()


def _seed_shipment(
    factory,
    key,
    *,
    delivery_status=None,
    current_status=ShipmentStatus.IN_TRANSIT,
    data_origin=DataOrigin.HISTORICAL,
    expected_delivery_at=None,
):
    with factory() as session:
        shipment = make_shipment(
            session,
            key,
            data_origin=data_origin,
            status=current_status,
            expected_delivery_at=expected_delivery_at,
            scheduled_days=3,
            order_value=Decimal("600.00"),
        )
        shipment.delivery_status = delivery_status
        session.flush()
        session.commit()
        return shipment.id


def test_predict_delay_success(api_client, trained_artifact):
    client, factory = api_client
    shipment_id = _seed_shipment(factory, "pred-ok", delivery_status="Late delivery")

    response = client.post("/api/v1/predictions/delay", json={"shipment_id": shipment_id})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "model_prediction"
    assert 0.0 <= body["delay_probability"] <= 1.0
    assert body["model_version"] == "delay-model-v1"
    assert body["observed"]["delivery_status"] == "Late delivery"
    assert body["observed"]["observed_is_late"] == 1
    assert set(body["features_used"]) == set(FEATURE_COLUMNS)
    assert set(body["features_used"]).isdisjoint(LEAKAGE_COLUMNS)
    assert "delivery_status" not in body["features_used"]


def test_predict_unknown_shipment_404(api_client, trained_artifact):
    client, _ = api_client
    response = client.post("/api/v1/predictions/delay", json={"shipment_id": 999999})
    assert response.status_code == 404


def test_predict_canceled_shipment_422(api_client, trained_artifact):
    client, factory = api_client
    shipment_id = _seed_shipment(
        factory,
        "pred-canceled",
        delivery_status="Shipping canceled",
        current_status=ShipmentStatus.CANCELED,
    )
    response = client.post("/api/v1/predictions/delay", json={"shipment_id": shipment_id})
    assert response.status_code == 422


def test_model_unavailable_returns_503_and_monitoring_still_works(api_client, missing_model):
    client, factory = api_client
    shipment_id = _seed_shipment(factory, "pred-no-model", delivery_status="Shipping on time")

    response = client.post("/api/v1/predictions/delay", json={"shipment_id": shipment_id})
    assert response.status_code == 503

    with factory() as session:
        make_shipment(
            session,
            "mon-without-model",
            data_origin=DataOrigin.SIMULATED,
            status=ShipmentStatus.IN_TRANSIT,
            expected_delivery_at=NOW - timedelta(days=2),
        )
        session.flush()
        summary = run_monitoring(session, now=NOW, config=MonitoringConfig(), commit=False)
        assert summary.shipments_evaluated >= 1
        session.rollback()


def test_model_info_available(api_client, trained_artifact):
    client, _ = api_client
    response = client.get("/api/v1/model/info")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["model_version"] == "delay-model-v1"
    assert body["prediction_point"] == "order_placement"
    assert body["features"] == FEATURE_COLUMNS


def test_model_info_unavailable(api_client, missing_model):
    client, _ = api_client
    response = client.get("/api/v1/model/info")
    assert response.status_code == 200
    assert response.json()["available"] is False


def test_product_category_is_deterministic_for_multicategory_orders(
    api_client, trained_artifact
):
    """Training and API inference must both pick the lowest-OrderItem.id category."""
    client, factory = api_client
    with factory() as session:
        customer, _ = ensure_simulated_customer_product(session)
        low = Product(
            source_system="mltest", source_product_id=101, name="Low",
            category_name="Alpha", price=Decimal("10"),
        )
        high = Product(
            source_system="mltest", source_product_id=102, name="High",
            category_name="Beta", price=Decimal("10"),
        )
        session.add_all([low, high])
        session.flush()

        order = Order(
            source_system="mltest",
            source_order_id=9001,
            customer_id=customer.id,
            order_datetime=datetime(2020, 1, 1, tzinfo=timezone.utc),
            order_status="COMPLETE",
            shipping_mode="Standard Class",
            market="Europe",
            order_region="Western Europe",
            order_country="France",
            payment_type="DEBIT",
            data_origin=DataOrigin.HISTORICAL,
        )
        session.add(order)
        session.flush()

        item_low = OrderItem(
            order_id=order.id, product_id=low.id, source_system="mltest",
            source_order_item_id=1, quantity=1, item_total=Decimal("10"),
        )
        session.add(item_low)
        session.flush()
        item_high = OrderItem(
            order_id=order.id, product_id=high.id, source_system="mltest",
            source_order_item_id=2, quantity=1, item_total=Decimal("20"),
        )
        session.add(item_high)
        session.flush()

        shipment = Shipment(
            order_id=order.id,
            source_system="mltest",
            source_shipment_key="mltest:multi-category",
            shipping_mode="Standard Class",
            scheduled_days=3,
            actual_days=5,
            delivery_status="Late delivery",
            current_status=ShipmentStatus.DELIVERED,
            data_origin=DataOrigin.HISTORICAL,
        )
        session.add(shipment)
        session.flush()
        shipment_id = shipment.id
        assert item_low.id < item_high.id

        frame = build_training_frame(session)
        row = frame.loc[frame["shipment_id"] == shipment_id].iloc[0]
        assert row["product_category"] == "Alpha"  # lowest OrderItem.id
        session.commit()

    response = client.post("/api/v1/predictions/delay", json={"shipment_id": shipment_id})
    assert response.status_code == 200
    assert response.json()["features_used"]["product_category"] == "Alpha"

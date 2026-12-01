"""Integration tests for monitoring, risk persistence and recurrence."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.db.models import Alert, MonitoringState, RiskAssessment, ShipmentEvent
from app.db.models.enums import (
    AlertSeverity,
    AlertStatus,
    DataOrigin,
    EventSourceType,
    EventType,
    RiskMethod,
    ShipmentStatus,
)
from app.services import alerts as alerts_service
from app.services.monitoring import (
    RULE_DELAY,
    RULE_INACTIVITY,
    RULE_OVERDUE,
    MonitoringConfig,
    run_monitoring,
)
from tests.integration._support import make_shipment

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _alerts_for(session, shipment_id, rule_id=None):
    stmt = select(Alert).where(Alert.shipment_id == shipment_id)
    if rule_id:
        stmt = stmt.where(Alert.rule_id == rule_id)
    return list(session.scalars(stmt).all())


def test_overdue_alert_created(db_session):
    shipment = make_shipment(
        db_session, "mon-overdue", expected_delivery_at=NOW - timedelta(days=2)
    )
    summary = run_monitoring(db_session, now=NOW, config=MonitoringConfig())

    alerts = _alerts_for(db_session, shipment.id, RULE_OVERDUE)
    assert summary.shipments_evaluated == 1
    assert summary.alerts_created >= 1
    assert len(alerts) == 1
    assert alerts[0].severity == AlertSeverity.HIGH
    assert alerts[0].evidence["data_origin"] == "simulated"
    assert alerts[0].evidence["simulated"] is True


def test_on_time_shipment_has_no_alert(db_session):
    make_shipment(db_session, "mon-ontime", expected_delivery_at=NOW + timedelta(days=2))
    summary = run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assert summary.alerts_created == 0


def test_historical_shipments_never_alerted_or_scored(db_session):
    shipment = make_shipment(
        db_session,
        "mon-historical",
        data_origin=DataOrigin.HISTORICAL,
        status=ShipmentStatus.IN_TRANSIT,
        expected_delivery_at=NOW - timedelta(days=2000),
        events=[(EventType.IN_TRANSIT, NOW - timedelta(days=1), NOW - timedelta(hours=1))],
    )
    original_expected = shipment.expected_delivery_at

    summary = run_monitoring(db_session, now=NOW, config=MonitoringConfig())

    assert summary.shipments_evaluated == 0
    assert db_session.scalar(select(func.count()).select_from(Alert)) == 0
    assert db_session.scalar(select(func.count()).select_from(RiskAssessment)) == 0
    db_session.refresh(shipment)
    assert shipment.expected_delivery_at == original_expected
    assert shipment.data_origin == DataOrigin.HISTORICAL


def test_canceled_shipment_has_no_alert(db_session):
    make_shipment(
        db_session, "mon-canceled", status=ShipmentStatus.CANCELED,
        expected_delivery_at=NOW - timedelta(days=5),
    )
    summary = run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assert summary.alerts_created == 0


def test_inactivity_alert(db_session):
    shipment = make_shipment(
        db_session, "mon-inactive", expected_delivery_at=NOW + timedelta(days=1),
        events=[(EventType.IN_TRANSIT, NOW - timedelta(hours=30), NOW - timedelta(hours=30))],
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    alerts = _alerts_for(db_session, shipment.id, RULE_INACTIVITY)
    assert len(alerts) == 1
    assert alerts[0].severity == AlertSeverity.MEDIUM


def test_delay_alert(db_session):
    shipment = make_shipment(
        db_session, "mon-delay", status=ShipmentStatus.DELAY_REPORTED,
        expected_delivery_at=NOW + timedelta(days=1),
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    alerts = _alerts_for(db_session, shipment.id, RULE_DELAY)
    assert len(alerts) == 1
    assert alerts[0].severity == AlertSeverity.HIGH


def test_rerun_does_not_duplicate(db_session):
    shipment = make_shipment(
        db_session, "mon-rerun", expected_delivery_at=NOW - timedelta(days=2)
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assert len(_alerts_for(db_session, shipment.id, RULE_OVERDUE)) == 1
    state = db_session.scalar(
        select(MonitoringState).where(
            MonitoringState.rule_id == RULE_OVERDUE,
            MonitoringState.entity_id == shipment.id,
        )
    )
    assert state is not None and state.is_triggered is True


def test_resolved_alert_is_not_recreated_while_condition_persists(db_session):
    shipment = make_shipment(
        db_session, "mon-resolve", expected_delivery_at=NOW - timedelta(days=2)
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    alert = _alerts_for(db_session, shipment.id, RULE_OVERDUE)[0]
    alerts_service.resolve_alert(alert, note="acknowledged manually", now=NOW)
    db_session.flush()

    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assert len(_alerts_for(db_session, shipment.id, RULE_OVERDUE)) == 1


def test_terminal_clears_state(db_session):
    shipment = make_shipment(
        db_session, "mon-terminal", expected_delivery_at=NOW - timedelta(days=2)
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    state = db_session.scalar(
        select(MonitoringState).where(
            MonitoringState.rule_id == RULE_OVERDUE,
            MonitoringState.entity_id == shipment.id,
        )
    )
    assert state is not None and state.is_triggered is True

    shipment.current_status = ShipmentStatus.DELIVERED
    db_session.flush()
    summary = run_monitoring(db_session, now=NOW, config=MonitoringConfig())

    db_session.refresh(state)
    assert state.is_triggered is False
    assert state.last_cleared_at is not None
    assert summary.states_cleared >= 1
    remaining = _alerts_for(db_session, shipment.id, RULE_OVERDUE)
    assert len(remaining) == 1  # history retained
    assert remaining[0].status == AlertStatus.RESOLVED


def test_condition_clears_then_reoccurs_creates_new_alert(db_session):
    shipment = make_shipment(
        db_session, "mon-reoccur", expected_delivery_at=NOW + timedelta(days=1),
        events=[(EventType.IN_TRANSIT, NOW - timedelta(hours=25), NOW - timedelta(hours=25))],
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assert len(_alerts_for(db_session, shipment.id, RULE_INACTIVITY)) == 1
    first_alert = _alerts_for(db_session, shipment.id, RULE_INACTIVITY)[0]

    fresh = ShipmentEvent(
        event_id="mon-reoccur:fresh",
        shipment_id=shipment.id,
        event_type=EventType.IN_TRANSIT,
        event_time=NOW - timedelta(hours=1),
        ingested_at=NOW - timedelta(hours=1),
        source_type=EventSourceType.SIMULATOR,
        payload={"simulated": True},
    )
    db_session.add(fresh)
    db_session.flush()
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())  # condition clears
    db_session.refresh(first_alert)
    assert first_alert.status == AlertStatus.RESOLVED

    fresh.ingested_at = NOW - timedelta(hours=48)
    db_session.flush()
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())  # re-occurs

    assert len(_alerts_for(db_session, shipment.id, RULE_INACTIVITY)) == 2


def test_risk_assessment_persisted(db_session):
    shipment = make_shipment(
        db_session, "mon-risk", expected_delivery_at=NOW - timedelta(days=2)
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assessment = db_session.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.shipment_id == shipment.id)
        .order_by(RiskAssessment.id.desc())
    ).first()
    assert assessment is not None
    assert assessment.method == RiskMethod.RULE
    assert assessment.model_version == "rules-v1"
    assert assessment.score is not None
    assert assessment.factors["label"] == "heuristic_risk_index"


def test_insufficient_data_risk_has_null_score(db_session):
    shipment = make_shipment(
        db_session, "mon-insufficient", expected_delivery_at=None
    )
    run_monitoring(db_session, now=NOW, config=MonitoringConfig())
    assessment = db_session.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.shipment_id == shipment.id)
        .order_by(RiskAssessment.id.desc())
    ).first()
    assert assessment is not None
    assert assessment.score is None
    assert assessment.category == "insufficient_data"
    assert assessment.factors["assessed"] is False

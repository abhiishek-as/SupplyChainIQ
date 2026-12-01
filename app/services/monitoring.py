"""Shipment monitoring, alert generation and recurrence state (Phase 4).

Operational monitoring applies only to **non-terminal, non-historical** shipments
(``current_status not in {delivered, canceled}`` and ``data_origin != historical``).
Historical DataCo records (expected delivery in 2015–2018) are never treated as
operational, so they cannot produce false overdue alerts.

Alerts are created only on a false→true condition transition tracked in
``monitoring_states``. This means resolving an alert while its condition remains
active does not recreate it; a new alert appears only after the condition clears
and later reoccurs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import MonitoringState, Order, Shipment, ShipmentEvent
from app.db.models.enums import (
    AlertSeverity,
    DataOrigin,
    EventSourceType,
    RiskEntityType,
    ShipmentStatus,
)
from app.services import alerts as alerts_service
from app.services import risk as risk_service

RULE_OVERDUE = "OVERDUE_SHIPMENT"
RULE_INACTIVITY = "SHIPMENT_INACTIVITY"
RULE_DELAY = "DELAY_REPORTED"

TERMINAL_STATUSES = (ShipmentStatus.DELIVERED, ShipmentStatus.CANCELED)
SHIPMENT_ENTITY = RiskEntityType.SHIPMENT


@dataclass(frozen=True)
class MonitoringConfig:
    overdue_grace_hours: float = 0.0
    overdue_high_hours: float = 48.0
    overdue_critical_hours: float = 120.0
    inactivity_hours: float = 24.0
    inactivity_high_multiplier: float = 2.0

    @classmethod
    def from_settings(cls, settings=None) -> "MonitoringConfig":
        if settings is None:
            from app.core.config import get_settings

            settings = get_settings()
        return cls(
            overdue_grace_hours=settings.monitoring_overdue_grace_hours,
            overdue_high_hours=settings.monitoring_overdue_high_hours,
            overdue_critical_hours=settings.monitoring_overdue_critical_hours,
            inactivity_hours=settings.monitoring_inactivity_hours,
            inactivity_high_multiplier=settings.monitoring_inactivity_high_multiplier,
        )


@dataclass
class RuleEvaluation:
    rule_id: str
    triggered: bool
    severity: AlertSeverity | None
    evidence: dict


@dataclass
class MonitoringSummary:
    shipments_evaluated: int = 0
    alerts_created: int = 0
    alerts_skipped: int = 0
    risk_assessed: int = 0
    risk_insufficient: int = 0
    states_cleared: int = 0


def should_create_alert(previous_triggered: bool, triggered: bool) -> bool:
    """Create an alert only on a false→true transition."""
    return triggered and not previous_triggered


def build_dedup_key(rule_id: str, entity_id: int, episode: int) -> str:
    return f"{rule_id}:shipment:{entity_id}:episode:{episode}"


def list_operational_shipments(session: Session) -> list[Shipment]:
    """Non-terminal and non-historical shipments only."""
    return list(
        session.scalars(
            select(Shipment)
            .options(selectinload(Shipment.order).selectinload(Order.items))
            .where(
                Shipment.current_status.notin_(TERMINAL_STATUSES),
                Shipment.data_origin != DataOrigin.HISTORICAL,
            )
            .order_by(Shipment.id)
        ).all()
    )


def _latest_event(session: Session, shipment_id: int) -> ShipmentEvent | None:
    return session.scalars(
        select(ShipmentEvent)
        .where(ShipmentEvent.shipment_id == shipment_id)
        .order_by(ShipmentEvent.ingested_at.desc(), ShipmentEvent.id.desc())
        .limit(1)
    ).first()


def _order_value(shipment: Shipment) -> Decimal | None:
    totals = [
        item.item_total
        for item in (shipment.order.items if shipment.order is not None else [])
        if item.item_total is not None
    ]
    if not totals:
        return None
    return sum(totals, Decimal("0"))


def evaluate_overdue(
    shipment: Shipment, now: datetime, config: MonitoringConfig
) -> RuleEvaluation:
    expected = shipment.expected_delivery_at
    if expected is None:
        return RuleEvaluation(
            RULE_OVERDUE, False, None,
            {"insufficient_data": "expected_delivery_at unavailable"},
        )
    hours_overdue = (now - expected).total_seconds() / 3600.0
    triggered = hours_overdue > config.overdue_grace_hours
    severity = None
    if triggered:
        if hours_overdue >= config.overdue_critical_hours:
            severity = AlertSeverity.CRITICAL
        elif hours_overdue >= config.overdue_high_hours:
            severity = AlertSeverity.HIGH
        else:
            severity = AlertSeverity.MEDIUM
    evidence = {
        "rule_id": RULE_OVERDUE,
        "expected_delivery_at": expected.isoformat(),
        "now": now.isoformat(),
        "hours_overdue": round(hours_overdue, 3),
        "days_overdue": round(hours_overdue / 24.0, 3),
        "thresholds_hours": {
            "grace": config.overdue_grace_hours,
            "high": config.overdue_high_hours,
            "critical": config.overdue_critical_hours,
        },
        "current_status": shipment.current_status.value,
        "scheduled_days": shipment.scheduled_days,
        "shipped_at": shipment.shipped_at.isoformat() if shipment.shipped_at else None,
        "source_order_id": shipment.order.source_order_id if shipment.order else None,
    }
    return RuleEvaluation(RULE_OVERDUE, triggered, severity, evidence)


def evaluate_inactivity(
    shipment: Shipment,
    last_event: ShipmentEvent | None,
    now: datetime,
    config: MonitoringConfig,
) -> RuleEvaluation:
    if last_event is None:
        return RuleEvaluation(
            RULE_INACTIVITY, False, None, {"insufficient_data": "no shipment events"}
        )
    hours_since = (now - last_event.ingested_at).total_seconds() / 3600.0
    triggered = hours_since > config.inactivity_hours
    severity = None
    if triggered:
        severity = (
            AlertSeverity.HIGH
            if hours_since >= config.inactivity_high_multiplier * config.inactivity_hours
            else AlertSeverity.MEDIUM
        )
    evidence = {
        "rule_id": RULE_INACTIVITY,
        "last_event_ingested_at": last_event.ingested_at.isoformat(),
        "last_event_type": last_event.event_type.value,
        "last_event_source_type": last_event.source_type.value,
        "hours_since_last_event": round(hours_since, 3),
        "inactivity_threshold_hours": config.inactivity_hours,
        "high_multiplier": config.inactivity_high_multiplier,
    }
    return RuleEvaluation(RULE_INACTIVITY, triggered, severity, evidence)


def evaluate_delay(
    shipment: Shipment, last_event: ShipmentEvent | None
) -> RuleEvaluation:
    triggered = shipment.current_status == ShipmentStatus.DELAY_REPORTED
    evidence = {
        "rule_id": RULE_DELAY,
        "current_status": shipment.current_status.value,
        "last_event_id": last_event.event_id if last_event else None,
        "last_event_time": last_event.event_time.isoformat() if last_event else None,
        "last_event_source_type": last_event.source_type.value if last_event else None,
    }
    return RuleEvaluation(
        RULE_DELAY, triggered, AlertSeverity.HIGH if triggered else None, evidence
    )


def _get_state(
    session: Session, rule_id: str, entity_id: int
) -> MonitoringState | None:
    return session.scalars(
        select(MonitoringState).where(
            MonitoringState.rule_id == rule_id,
            MonitoringState.entity_type == SHIPMENT_ENTITY,
            MonitoringState.entity_id == entity_id,
        )
    ).first()


def _create_state(
    session: Session, rule_id: str, entity_id: int, now: datetime
) -> MonitoringState:
    state = MonitoringState(
        rule_id=rule_id,
        entity_type=SHIPMENT_ENTITY,
        entity_id=entity_id,
        is_triggered=False,
        last_evaluated_at=now,
    )
    session.add(state)
    session.flush()
    return state


def _simulated(shipment: Shipment, last_event: ShipmentEvent | None) -> bool:
    return shipment.data_origin == DataOrigin.SIMULATED or (
        last_event is not None and last_event.source_type == EventSourceType.SIMULATOR
    )


def run_monitoring(
    session: Session,
    *,
    now: datetime | None = None,
    config: MonitoringConfig | None = None,
    commit: bool = False,
) -> MonitoringSummary:
    now = now or datetime.now(timezone.utc)
    config = config or MonitoringConfig.from_settings()
    summary = MonitoringSummary()
    evaluated_ids: set[int] = set()

    for shipment in list_operational_shipments(session):
        evaluated_ids.add(shipment.id)
        summary.shipments_evaluated += 1
        last_event = _latest_event(session, shipment.id)

        assessment = risk_service.assess_and_store(
            session,
            shipment=shipment,
            now=now,
            last_event=last_event,
            order_value=_order_value(shipment),
            inactivity_hours=config.inactivity_hours,
        )
        summary.risk_assessed += 1
        if assessment.category == risk_service.CATEGORY_INSUFFICIENT:
            summary.risk_insufficient += 1

        evaluations = (
            evaluate_overdue(shipment, now, config),
            evaluate_inactivity(shipment, last_event, now, config),
            evaluate_delay(shipment, last_event),
        )
        simulated = _simulated(shipment, last_event)

        for evaluation in evaluations:
            state = _get_state(session, evaluation.rule_id, shipment.id)
            previous_triggered = bool(state.is_triggered) if state else False

            if evaluation.triggered:
                if should_create_alert(previous_triggered, True):
                    if alerts_service.has_active_alert(
                        session,
                        rule_id=evaluation.rule_id,
                        entity_type=SHIPMENT_ENTITY,
                        entity_id=shipment.id,
                    ):
                        summary.alerts_skipped += 1
                    else:
                        episode = (
                            alerts_service.count_alerts(
                                session,
                                rule_id=evaluation.rule_id,
                                entity_type=SHIPMENT_ENTITY,
                                entity_id=shipment.id,
                            )
                            + 1
                        )
                        evidence = {
                            **evaluation.evidence,
                            "entity_type": "shipment",
                            "entity_id": shipment.id,
                            "data_origin": shipment.data_origin.value,
                            "simulated": simulated,
                        }
                        alerts_service.create_alert(
                            session,
                            rule_id=evaluation.rule_id,
                            alert_type=evaluation.rule_id,
                            severity=evaluation.severity or AlertSeverity.MEDIUM,
                            entity_type=SHIPMENT_ENTITY,
                            entity_id=shipment.id,
                            shipment_id=shipment.id,
                            evidence=evidence,
                            detected_at=now,
                            dedup_key=build_dedup_key(
                                evaluation.rule_id, shipment.id, episode
                            ),
                        )
                        summary.alerts_created += 1
                    if state is None:
                        state = _create_state(session, evaluation.rule_id, shipment.id, now)
                    state.is_triggered = True
                    state.first_triggered_at = now
                if state is not None:
                    state.last_evaluated_at = now
            else:
                if state is not None and state.is_triggered:
                    state.is_triggered = False
                    state.last_cleared_at = now
                    # Close the active alert(s) for the cleared condition so a
                    # later reoccurrence can open a fresh episode.
                    alerts_service.resolve_active_alerts(
                        session,
                        rule_id=evaluation.rule_id,
                        entity_type=SHIPMENT_ENTITY,
                        entity_id=shipment.id,
                        note="Auto-resolved: condition cleared",
                        now=now,
                    )
                if state is not None:
                    state.last_evaluated_at = now

    # Reconciliation: clear triggered states whose shipment is no longer
    # operational (terminal delivered/canceled, historical, or missing).
    triggered_states = session.scalars(
        select(MonitoringState).where(MonitoringState.is_triggered.is_(True))
    ).all()
    for state in triggered_states:
        if state.entity_type != SHIPMENT_ENTITY:
            continue
        if state.entity_id not in evaluated_ids:
            state.is_triggered = False
            state.last_cleared_at = now
            state.last_evaluated_at = now
            alerts_service.resolve_active_alerts(
                session,
                rule_id=state.rule_id,
                entity_type=state.entity_type,
                entity_id=state.entity_id,
                note="Auto-resolved: shipment no longer operational",
                now=now,
            )
            summary.states_cleared += 1

    session.flush()
    if commit:
        session.commit()
    return summary


def list_states(session: Session) -> list[MonitoringState]:
    return list(session.scalars(select(MonitoringState).order_by(MonitoringState.id)).all())

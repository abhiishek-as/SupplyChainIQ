"""Alert persistence, deduplication helpers and lifecycle (Phase 4)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Alert
from app.db.models.enums import AlertSeverity, AlertStatus, RiskEntityType
from app.services.shipments import PageResult

ACTIVE_ALERT_STATUSES = (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)


class AlertTransitionError(ValueError):
    """Raised when an invalid alert lifecycle transition is requested."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_alert(session: Session, alert_id: int) -> Alert | None:
    return session.get(Alert, alert_id)


def list_alerts(
    session: Session,
    *,
    limit: int,
    offset: int,
    status: AlertStatus | None = None,
    severity: AlertSeverity | None = None,
    alert_type: str | None = None,
    shipment_id: int | None = None,
    entity_type: RiskEntityType | None = None,
) -> PageResult:
    conditions = []
    if status is not None:
        conditions.append(Alert.status == status)
    if severity is not None:
        conditions.append(Alert.severity == severity)
    if alert_type is not None:
        conditions.append(Alert.alert_type == alert_type)
    if shipment_id is not None:
        conditions.append(Alert.shipment_id == shipment_id)
    if entity_type is not None:
        conditions.append(Alert.entity_type == entity_type)

    base = select(Alert)
    count_base = select(func.count()).select_from(Alert)
    if conditions:
        base = base.where(*conditions)
        count_base = count_base.where(*conditions)

    total = int(session.scalar(count_base) or 0)
    items = list(
        session.scalars(
            base.order_by(Alert.detected_at.desc(), Alert.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PageResult(items=items, total=total)


def has_active_alert(
    session: Session,
    *,
    rule_id: str,
    entity_type: RiskEntityType,
    entity_id: int,
) -> bool:
    return (
        session.scalar(
            select(func.count())
            .select_from(Alert)
            .where(
                Alert.rule_id == rule_id,
                Alert.entity_type == entity_type,
                Alert.entity_id == entity_id,
                Alert.status.in_(ACTIVE_ALERT_STATUSES),
            )
        )
        or 0
    ) > 0


def count_alerts(
    session: Session,
    *,
    rule_id: str,
    entity_type: RiskEntityType,
    entity_id: int,
) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(Alert)
            .where(
                Alert.rule_id == rule_id,
                Alert.entity_type == entity_type,
                Alert.entity_id == entity_id,
            )
        )
        or 0
    )


def create_alert(
    session: Session,
    *,
    rule_id: str,
    alert_type: str,
    severity: AlertSeverity,
    entity_type: RiskEntityType,
    entity_id: int,
    shipment_id: int | None,
    evidence: dict,
    detected_at: datetime,
    dedup_key: str,
) -> Alert:
    alert = Alert(
        alert_type=alert_type,
        severity=severity,
        entity_type=entity_type,
        entity_id=entity_id,
        shipment_id=shipment_id,
        rule_id=rule_id,
        dedup_key=dedup_key,
        status=AlertStatus.OPEN,
        evidence=evidence,
        detected_at=detected_at,
    )
    session.add(alert)
    session.flush()
    return alert


def resolve_active_alerts(
    session: Session,
    *,
    rule_id: str,
    entity_type: RiskEntityType,
    entity_id: int,
    note: str,
    now: datetime | None = None,
) -> int:
    """Auto-resolve any active alert for a rule+entity (condition cleared)."""
    now = now or _utcnow()
    active = list(
        session.scalars(
            select(Alert).where(
                Alert.rule_id == rule_id,
                Alert.entity_type == entity_type,
                Alert.entity_id == entity_id,
                Alert.status.in_(ACTIVE_ALERT_STATUSES),
            )
        ).all()
    )
    for alert in active:
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = now
        alert.resolution_note = note
    return len(active)


def acknowledge_alert(alert: Alert, *, now: datetime | None = None) -> Alert:
    now = now or _utcnow()
    if alert.status == AlertStatus.RESOLVED:
        raise AlertTransitionError("A resolved alert cannot be acknowledged")
    if alert.status == AlertStatus.ACKNOWLEDGED:
        return alert
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = now
    return alert


def resolve_alert(alert: Alert, *, note: str, now: datetime | None = None) -> Alert:
    now = now or _utcnow()
    if alert.status == AlertStatus.RESOLVED:
        raise AlertTransitionError("Alert is already resolved")
    if not note or not note.strip():
        raise AlertTransitionError("A resolution note is required")
    alert.status = AlertStatus.RESOLVED
    alert.resolved_at = now
    alert.resolution_note = note.strip()
    return alert

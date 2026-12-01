"""Alert endpoints (Phase 4).

Alerts expose their rule, evidence and provenance; no customer PII is returned.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.models import Alert
from app.db.models.enums import AlertSeverity, AlertStatus, RiskEntityType
from app.db.session import get_db
from app.schemas.alerts import AlertAction, AlertRead, AlertUpdate
from app.schemas.common import Page
from app.services import alerts as alerts_service

router = APIRouter(prefix="/api/v1", tags=["alerts"])


def _alert_read(alert: Alert) -> AlertRead:
    return AlertRead(
        id=alert.id,
        alert_type=alert.alert_type,
        severity=alert.severity.value,
        status=alert.status.value,
        entity_type=alert.entity_type.value if alert.entity_type else None,
        entity_id=alert.entity_id,
        shipment_id=alert.shipment_id,
        rule_id=alert.rule_id,
        evidence=alert.evidence,
        detected_at=alert.detected_at,
        acknowledged_at=alert.acknowledged_at,
        resolved_at=alert.resolved_at,
        resolution_note=alert.resolution_note,
    )


@router.get("/alerts", response_model=Page[AlertRead])
def list_alerts(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    alert_status: Annotated[AlertStatus | None, Query(alias="status")] = None,
    severity: Annotated[AlertSeverity | None, Query()] = None,
    alert_type: Annotated[str | None, Query(max_length=50)] = None,
    shipment_id: Annotated[int | None, Query(ge=1)] = None,
    entity_type: Annotated[RiskEntityType | None, Query()] = None,
    db: Session = Depends(get_db),
) -> Page[AlertRead]:
    result = alerts_service.list_alerts(
        db,
        limit=limit,
        offset=offset,
        status=alert_status,
        severity=severity,
        alert_type=alert_type,
        shipment_id=shipment_id,
        entity_type=entity_type,
    )
    return Page(
        items=[_alert_read(a) for a in result.items],
        total=result.total,
        limit=limit,
        offset=offset,
    )


@router.get("/alerts/{alert_id}", response_model=AlertRead)
def get_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertRead:
    alert = alerts_service.get_alert(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return _alert_read(alert)


@router.patch("/alerts/{alert_id}", response_model=AlertRead)
def update_alert(
    alert_id: int, payload: AlertUpdate, db: Session = Depends(get_db)
) -> AlertRead:
    alert = alerts_service.get_alert(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    try:
        if payload.action == AlertAction.RESOLVE:
            if not payload.resolution_note or not payload.resolution_note.strip():
                raise HTTPException(
                    status_code=422,
                    detail="resolution_note is required to resolve an alert",
                )
            alerts_service.resolve_alert(alert, note=payload.resolution_note)
        else:
            alerts_service.acknowledge_alert(alert)
    except alerts_service.AlertTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    db.commit()
    return _alert_read(alert)

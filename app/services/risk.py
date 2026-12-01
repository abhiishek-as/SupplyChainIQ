"""Explainable rule-based risk index (Phase 4).

This is a **heuristic risk index (0–100), not a probability or confidence**.
It is deterministic: the same inputs and ``now`` produce the same index. It is
computed only for operational shipments (see monitoring) and never for terminal
historical records.

Factors are split into:
* **operational signals** — change over time / with events (overdue pressure,
  delay signal, inactivity);
* **exposure/context factors** — static order attributes that modulate impact
  (scheduled duration, shipping mode, order value).

Missing data must never look like low risk: if the core input
``expected_delivery_at`` is absent the assessment is ``insufficient_data`` with a
NULL score, and every factor reports ``insufficient_data`` + ``missing_inputs``
plus a ``data_completeness`` coverage ratio.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import RiskAssessment, Shipment
from app.db.models.enums import RiskEntityType, RiskMethod, ShipmentStatus
from app.services.shipments import PageResult

RISK_RULES_VERSION = "rules-v1"
RISK_LABEL = "heuristic_risk_index"
CATEGORY_INSUFFICIENT = "insufficient_data"

# Category bands on the 0–100 index.
CATEGORY_THRESHOLDS = {"medium": 25.0, "high": 50.0, "critical": 75.0}

# Weighted factor maxima (sum = 100). Weather is contextual only (0 points).
MAX_OVERDUE = 35.0
MAX_DELAY = 25.0
MAX_INACTIVITY = 15.0
MAX_SCHEDULE = 10.0
MAX_MODE = 10.0
MAX_VALUE = 5.0
WEIGHTED_FACTOR_COUNT = 6

MODE_EXPOSURE = {
    "Same Day": 10.0,
    "First Class": 8.0,
    "Second Class": 5.0,
    "Standard Class": 3.0,
}

FACTOR_CLASSES = {
    "overdue_pressure": "operational",
    "delay_signal": "operational",
    "inactivity": "operational",
    "schedule_exposure": "exposure",
    "mode_exposure": "exposure",
    "value_exposure": "exposure",
}


@dataclass
class FactorResult:
    name: str
    points: float
    factor_class: str
    reason: str
    insufficient_data: bool = False
    inputs: dict = field(default_factory=dict)


@dataclass
class RiskResult:
    assessed: bool
    score: float | None
    category: str
    factors: list[FactorResult]
    data_completeness: float
    missing_inputs: list[str]
    rule_version: str = RISK_RULES_VERSION

    def to_factors_json(self) -> dict:
        available = sum(1 for f in self.factors if not f.insufficient_data)
        top = sorted(
            self.factors,
            key=lambda f: (f.points, f.factor_class == "operational"),
            reverse=True,
        )
        return {
            "rule_version": self.rule_version,
            "label": RISK_LABEL,
            "score": self.score,
            "category": self.category,
            "assessed": self.assessed,
            "data_completeness": round(self.data_completeness, 4),
            "missing_inputs": self.missing_inputs,
            "factors": {
                f.name: {
                    "points": f.points,
                    "class": f.factor_class,
                    "reason": f.reason,
                    "insufficient_data": f.insufficient_data,
                    "inputs": f.inputs,
                }
                for f in self.factors
            },
            "top_factors": [
                {"name": f.name, "points": f.points, "class": f.factor_class}
                for f in top[:3]
            ],
            "weighted_factor_count": WEIGHTED_FACTOR_COUNT,
            "available_factor_count": available,
            # Weather is contextual only and never applied without a defensible
            # shipment<->location mapping (see docs/risk.md).
            "weather_context": {
                "points": 0.0,
                "available": False,
                "reason": "no_defensible_location_mapping",
            },
        }


def categorize(score: float | None) -> str:
    if score is None:
        return CATEGORY_INSUFFICIENT
    if score >= CATEGORY_THRESHOLDS["critical"]:
        return "critical"
    if score >= CATEGORY_THRESHOLDS["high"]:
        return "high"
    if score >= CATEGORY_THRESHOLDS["medium"]:
        return "medium"
    return "low"


def _overdue_pressure(shipment: Shipment, now: datetime) -> FactorResult:
    expected = shipment.expected_delivery_at
    if expected is None:
        return FactorResult(
            "overdue_pressure", 0.0, "operational",
            "expected_delivery_at unavailable", insufficient_data=True,
            inputs={},
        )
    hours_overdue = (now - expected).total_seconds() / 3600.0
    hours_until_due = -hours_overdue
    if hours_overdue > 0:
        days_overdue = math.ceil(hours_overdue / 24.0)
        points = min(MAX_OVERDUE, 10.0 + 5.0 * days_overdue)
        reason = f"overdue by {hours_overdue:.1f}h"
    elif 0 <= hours_until_due <= 24:
        points = 5.0
        reason = "due within 24h"
    else:
        points = 0.0
        reason = "not yet due"
    return FactorResult(
        "overdue_pressure", points, "operational", reason,
        inputs={
            "expected_delivery_at": expected.isoformat(),
            "hours_overdue": round(hours_overdue, 3),
        },
    )


def _delay_signal(shipment: Shipment) -> FactorResult:
    triggered = shipment.current_status == ShipmentStatus.DELAY_REPORTED
    return FactorResult(
        "delay_signal", MAX_DELAY if triggered else 0.0, "operational",
        "explicit delay signal" if triggered else "no explicit delay",
        inputs={"current_status": shipment.current_status.value},
    )


def _inactivity(last_event, now: datetime, inactivity_hours: float) -> FactorResult:
    if last_event is None:
        return FactorResult(
            "inactivity", 0.0, "operational",
            "no shipment events (inactivity not assessable)",
            insufficient_data=True, inputs={},
        )
    hours_since = (now - last_event.ingested_at).total_seconds() / 3600.0
    if hours_since > inactivity_hours:
        points = MAX_INACTIVITY
        reason = f"no event for {hours_since:.1f}h (> {inactivity_hours}h)"
    elif hours_since >= 0.5 * inactivity_hours:
        points = 7.0
        reason = f"approaching inactivity threshold ({hours_since:.1f}h)"
    else:
        points = 0.0
        reason = "recent activity"
    return FactorResult(
        "inactivity", points, "operational", reason,
        inputs={
            "hours_since_last_event": round(hours_since, 3),
            "inactivity_hours": inactivity_hours,
        },
    )


def _schedule_exposure(shipment: Shipment) -> FactorResult:
    days = shipment.scheduled_days
    if days is None:
        return FactorResult(
            "schedule_exposure", 0.0, "exposure",
            "scheduled_days unavailable", insufficient_data=True, inputs={},
        )
    if days >= 4:
        points = MAX_SCHEDULE
    elif days >= 2:
        points = 6.0
    elif days >= 1:
        points = 3.0
    else:
        points = 0.0
    return FactorResult(
        "schedule_exposure", points, "exposure",
        f"scheduled transit {days} day(s)",
        inputs={"scheduled_days": days},
    )


def _mode_exposure(shipment: Shipment) -> FactorResult:
    mode = shipment.shipping_mode
    if mode is None:
        return FactorResult(
            "mode_exposure", 0.0, "exposure",
            "shipping_mode unavailable", insufficient_data=True, inputs={},
        )
    points = MODE_EXPOSURE.get(mode, 3.0)
    return FactorResult(
        "mode_exposure", points, "exposure",
        f"shipping mode '{mode}'",
        inputs={"shipping_mode": mode},
    )


def _value_exposure(order_value: Decimal | None) -> FactorResult:
    if order_value is None:
        return FactorResult(
            "value_exposure", 0.0, "exposure",
            "order value unavailable", insufficient_data=True, inputs={},
        )
    if order_value >= Decimal("1000"):
        points = MAX_VALUE
    elif order_value >= Decimal("500"):
        points = 3.0
    else:
        points = 0.0
    return FactorResult(
        "value_exposure", points, "exposure",
        f"order value {order_value}",
        inputs={"order_value": str(order_value)},
    )


def compute_risk(
    *,
    shipment: Shipment,
    now: datetime,
    last_event=None,
    order_value: Decimal | None = None,
    inactivity_hours: float = 24.0,
) -> RiskResult:
    """Compute the deterministic heuristic risk index for a shipment.

    Only pre-outcome fields are read. ``delivery_status``, ``actual_days``,
    ``actual_delivery_at`` and any ``Late_delivery_risk`` value are never used.
    """
    factors = [
        _overdue_pressure(shipment, now),
        _delay_signal(shipment),
        _inactivity(last_event, now, inactivity_hours),
        _schedule_exposure(shipment),
        _mode_exposure(shipment),
        _value_exposure(order_value),
    ]
    missing_inputs = [f.name for f in factors if f.insufficient_data]
    available = sum(1 for f in factors if not f.insufficient_data)
    completeness = available / WEIGHTED_FACTOR_COUNT

    # Core input: without expected delivery time the index is not trustworthy.
    assessed = shipment.expected_delivery_at is not None
    if not assessed:
        return RiskResult(
            assessed=False,
            score=None,
            category=CATEGORY_INSUFFICIENT,
            factors=factors,
            data_completeness=completeness,
            missing_inputs=missing_inputs,
        )

    score = round(sum(f.points for f in factors), 3)
    return RiskResult(
        assessed=True,
        score=score,
        category=categorize(score),
        factors=factors,
        data_completeness=completeness,
        missing_inputs=missing_inputs,
    )


def assess_and_store(
    session: Session,
    *,
    shipment: Shipment,
    now: datetime,
    last_event=None,
    order_value: Decimal | None = None,
    inactivity_hours: float = 24.0,
) -> RiskAssessment:
    """Compute and persist one append-only risk assessment row."""
    result = compute_risk(
        shipment=shipment,
        now=now,
        last_event=last_event,
        order_value=order_value,
        inactivity_hours=inactivity_hours,
    )
    assessment = RiskAssessment(
        entity_type=RiskEntityType.SHIPMENT,
        entity_id=shipment.id,
        shipment_id=shipment.id,
        method=RiskMethod.RULE,
        score=Decimal(str(result.score)) if result.score is not None else None,
        category=result.category,
        factors=result.to_factors_json(),
        model_version=RISK_RULES_VERSION,
        assessed_at=now,
    )
    session.add(assessment)
    session.flush()
    return assessment


def _latest_ids_subquery():
    """IDs of the latest assessment per shipment (append-only, max id wins)."""
    return (
        select(func.max(RiskAssessment.id))
        .where(RiskAssessment.shipment_id.isnot(None))
        .group_by(RiskAssessment.shipment_id)
    )


def latest_assessments(
    session: Session,
    *,
    limit: int,
    offset: int,
    category: str | None = None,
    min_score: float | None = None,
    shipment_id: int | None = None,
) -> PageResult:
    conditions = [RiskAssessment.id.in_(_latest_ids_subquery())]
    if category is not None:
        conditions.append(RiskAssessment.category == category)
    if min_score is not None:
        # SQL comparison excludes NULL scores (insufficient_data) naturally.
        conditions.append(RiskAssessment.score >= min_score)
    if shipment_id is not None:
        conditions.append(RiskAssessment.shipment_id == shipment_id)

    total = int(
        session.scalar(select(func.count()).select_from(RiskAssessment).where(*conditions))
        or 0
    )
    items = list(
        session.scalars(
            select(RiskAssessment)
            .where(*conditions)
            .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PageResult(items=items, total=total)


def get_latest_for_shipment(session: Session, shipment_id: int) -> RiskAssessment | None:
    return session.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.shipment_id == shipment_id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .limit(1)
    ).first()

"""Operational anomaly detection."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import DailyBaselineRecord, EventRecord
from app.metrics import compute_metrics
from app.models import AnomaliesResponse, Anomaly, AnomalySeverity
from app.store_config import resolve_store_id
from app.time_window import reporting_window


async def compute_anomalies(session: AsyncSession, store_id: str) -> AnomaliesResponse:
    canonical = resolve_store_id(store_id)
    now = datetime.now(timezone.utc)
    start, _, _ = await reporting_window(session, canonical)

    events = (
        await session.execute(
            select(EventRecord).where(
                and_(
                    EventRecord.store_id == canonical,
                    EventRecord.timestamp >= start,
                )
            )
        )
    ).scalars().all()

    anomalies: list[Anomaly] = []
    metrics = await compute_metrics(session, canonical)

    if metrics.queue_depth >= 3:
        anomalies.append(
            Anomaly(
                type="BILLING_QUEUE_SPIKE",
                severity=AnomalySeverity.WARN if metrics.queue_depth < 6 else AnomalySeverity.CRITICAL,
                message=f"Billing queue depth is {metrics.queue_depth}",
                suggested_action="Open additional billing counter or deploy floor staff to assist queue",
                detected_at=now,
            )
        )

    baseline = await session.get(DailyBaselineRecord, canonical)
    baseline_rate = baseline.avg_conversion_rate if baseline else 0.15
    if metrics.unique_visitors >= 5 and metrics.conversion_rate < baseline_rate * 0.7:
        anomalies.append(
            Anomaly(
                type="CONVERSION_DROP",
                severity=AnomalySeverity.WARN,
                message=(
                    f"Conversion rate {metrics.conversion_rate:.1%} is below 7-day baseline "
                    f"{baseline_rate:.1%}"
                ),
                suggested_action="Review staffing at billing and check for stock-outs in high-dwell zones",
                detected_at=now,
            )
        )

    zone_last_visit: dict[str, datetime] = {}
    for event in events:
        if event.event_type == "ZONE_ENTER" and event.zone_id:
            zone_last_visit[event.zone_id] = max(zone_last_visit.get(event.zone_id, event.timestamp), event.timestamp)

    for zone_id, last_seen in zone_last_visit.items():
        if zone_id == "ENTRY":
            continue
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if now - last_seen > timedelta(minutes=30):
            anomalies.append(
                Anomaly(
                    type="DEAD_ZONE",
                    severity=AnomalySeverity.INFO,
                    message=f"Zone {zone_id} has had no visits for over 30 minutes",
                    suggested_action="Verify merchandising placement and consider in-store promotion",
                    detected_at=now,
                )
            )

    if metrics.unique_visitors == 0:
        anomalies.append(
            Anomaly(
                type="ZERO_TRAFFIC",
                severity=AnomalySeverity.INFO,
                message="No customer visitors detected today",
                suggested_action="Confirm camera feeds and store operating hours",
                detected_at=now,
            )
        )

    return AnomaliesResponse(store_id=canonical, anomalies=anomalies)

"""Real-time store metrics computation."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta, timezone

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRecord, PosTransactionRecord
from app.models import MetricsResponse, ZoneMetric
from app.store_config import resolve_store_id
from app.time_window import reporting_window

CONVERSION_WINDOW = timedelta(minutes=5)


async def compute_metrics(session: AsyncSession, store_id: str) -> MetricsResponse:
    canonical = resolve_store_id(store_id)
    start, end, report_date = await reporting_window(session, canonical)

    events = (
        await session.execute(
            select(EventRecord).where(
                and_(
                    EventRecord.store_id == canonical,
                    EventRecord.timestamp >= start,
                    EventRecord.timestamp < end,
                    EventRecord.is_staff.is_(False),
                )
            )
        )
    ).scalars().all()

    pos_rows = (
        await session.execute(
            select(PosTransactionRecord).where(
                and_(
                    PosTransactionRecord.store_id == canonical,
                    PosTransactionRecord.timestamp >= start,
                    PosTransactionRecord.timestamp < end,
                )
            )
        )
    ).scalars().all()

    entry_visitors = {
        event.visitor_id
        for event in events
        if event.event_type in {"ENTRY", "REENTRY"}
    }
    unique_visitors = len(entry_visitors)

    billing_times: dict[str, list[datetime]] = defaultdict(list)
    for event in events:
        if event.zone_id == "BILLING" or event.event_type.startswith("BILLING"):
            billing_times[event.visitor_id].append(event.timestamp)

    converted = set()
    for txn in pos_rows:
        window_start = txn.timestamp - CONVERSION_WINDOW
        for visitor_id, timestamps in billing_times.items():
            if any(window_start <= ts <= txn.timestamp for ts in timestamps):
                converted.add(visitor_id)

    conversion_rate = (len(converted) / unique_visitors) if unique_visitors else 0.0

    zone_dwell: dict[str, list[int]] = defaultdict(list)
    zone_visits: dict[str, int] = defaultdict(int)
    for event in events:
        if event.zone_id and event.dwell_ms > 0:
            zone_dwell[event.zone_id].append(event.dwell_ms)
        if event.event_type == "ZONE_ENTER" and event.zone_id:
            zone_visits[event.zone_id] += 1

    avg_dwell_by_zone = [
        ZoneMetric(
            zone_id=zone,
            avg_dwell_ms=sum(values) / len(values) if values else 0.0,
            visit_count=zone_visits.get(zone, 0),
        )
        for zone, values in sorted(zone_dwell.items())
    ]

    queue_depth = max(
        (
            (event.metadata_json or {}).get("queue_depth") or 0
            for event in events
            if event.event_type == "BILLING_QUEUE_JOIN"
        ),
        default=0,
    )

    abandon_count = sum(1 for event in events if event.event_type == "BILLING_QUEUE_ABANDON")
    billing_joins = sum(1 for event in events if event.event_type == "BILLING_QUEUE_JOIN")
    abandonment_rate = (abandon_count / billing_joins) if billing_joins else 0.0

    return MetricsResponse(
        store_id=canonical,
        date=report_date.isoformat(),
        unique_visitors=unique_visitors,
        conversion_rate=round(conversion_rate, 4),
        converted_visitors=len(converted),
        avg_dwell_by_zone=avg_dwell_by_zone,
        queue_depth=int(queue_depth),
        abandonment_rate=round(abandonment_rate, 4),
    )

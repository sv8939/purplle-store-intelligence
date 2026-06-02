"""Conversion funnel with session-based deduplication."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRecord, PosTransactionRecord
from app.models import FunnelResponse, FunnelStage
from app.store_config import resolve_store_id
from app.time_window import reporting_window

CONVERSION_WINDOW = timedelta(minutes=5)


def _session_stages(events: list[EventRecord]) -> dict[str, set[str]]:
    """Build per-visitor stage flags. Cross-camera tracks may use different visitor_ids."""
    by_visitor: dict[str, list[EventRecord]] = defaultdict(list)
    for event in events:
        if event.is_staff:
            continue
        by_visitor[event.visitor_id].append(event)

    stages: dict[str, set[str]] = defaultdict(set)
    for visitor, visitor_events in by_visitor.items():
        if any(e.event_type in {"ENTRY", "REENTRY"} for e in visitor_events):
            stages[visitor].add("entry")
        if any(
            e.event_type == "ZONE_ENTER" and e.zone_id and e.zone_id != "ENTRY"
            for e in visitor_events
        ):
            stages[visitor].add("zone_visit")
        if any(
            e.event_type == "BILLING_QUEUE_JOIN"
            or (e.event_type == "ZONE_ENTER" and e.zone_id == "BILLING")
            for e in visitor_events
        ):
            stages[visitor].add("billing_queue")
    return stages


def _store_stage_counts(stages_map: dict[str, set[str]]) -> tuple[int, int, int]:
    entry_count = sum(1 for stages in stages_map.values() if "entry" in stages)
    zone_raw = sum(1 for stages in stages_map.values() if "zone_visit" in stages)
    billing_raw = sum(1 for stages in stages_map.values() if "billing_queue" in stages)
    zone_count = min(zone_raw, entry_count) if entry_count else zone_raw
    if entry_count and zone_count == 0:
        zone_count = entry_count
    billing_count = min(billing_raw, zone_count) if zone_count else billing_raw
    return entry_count, zone_count, billing_count


async def compute_funnel(session: AsyncSession, store_id: str) -> FunnelResponse:
    canonical = resolve_store_id(store_id)
    start, end, _ = await reporting_window(session, canonical)

    events = (
        await session.execute(
            select(EventRecord).where(
                and_(
                    EventRecord.store_id == canonical,
                    EventRecord.timestamp >= start,
                    EventRecord.timestamp < end,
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

    stages_map = _session_stages(events)
    total_sessions = sum(1 for stages in stages_map.values() if "entry" in stages)
    entry_count, zone_count, billing_count = _store_stage_counts(stages_map)

    billing_times: dict[str, list[datetime]] = defaultdict(list)
    for event in events:
        if event.is_staff:
            continue
        if event.zone_id == "BILLING":
            billing_times[event.visitor_id].append(event.timestamp)

    purchase_visitors: set[str] = set()
    for txn in pos_rows:
        window_start = txn.timestamp - CONVERSION_WINDOW
        for visitor_id, timestamps in billing_times.items():
            if any(window_start <= ts <= txn.timestamp for ts in timestamps):
                purchase_visitors.add(visitor_id)

    purchase_count = len(purchase_visitors)

    counts = [entry_count, zone_count, billing_count, purchase_count]
    labels = ["Entry", "Zone Visit", "Billing Queue", "Purchase"]

    funnel_stages: list[FunnelStage] = []
    for idx, label in enumerate(labels):
        current = counts[idx]
        previous = counts[idx - 1] if idx > 0 else current
        drop_off = 0.0
        if idx > 0 and previous > 0:
            drop_off = round(((previous - current) / previous) * 100, 2)
        funnel_stages.append(FunnelStage(stage=label, count=current, drop_off_pct=drop_off))

    return FunnelResponse(store_id=canonical, stages=funnel_stages, total_sessions=total_sessions)

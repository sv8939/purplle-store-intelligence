"""Shared time-window helpers for analytics queries."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRecord


async def reporting_window(
    session: AsyncSession, store_id: str
) -> tuple[datetime, datetime, date]:
    """Use today if events exist; otherwise fall back to latest event day."""
    today = date.today()
    start_today = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
    end_today = start_today + timedelta(days=1)

    count_today = await session.scalar(
        select(func.count())
        .select_from(EventRecord)
        .where(
            and_(
                EventRecord.store_id == store_id,
                EventRecord.timestamp >= start_today,
                EventRecord.timestamp < end_today,
            )
        )
    )
    if count_today and count_today > 0:
        return start_today, end_today, today

    latest = await session.scalar(
        select(func.max(EventRecord.timestamp)).where(EventRecord.store_id == store_id)
    )
    if latest is None:
        return start_today, end_today, today

    report_date = latest.date()
    start = datetime.combine(report_date, datetime.min.time(), tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return start, end, report_date

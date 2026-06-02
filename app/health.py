"""Service health and stale feed detection."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRecord, db_available
from app.models import HealthResponse, StoreHealth
from app.store_config import all_store_ids


async def compute_health(session: AsyncSession) -> HealthResponse:
    if not await db_available():
        return HealthResponse(status="degraded", stores=[], warnings=["database_unavailable"])

    now = datetime.now(timezone.utc)
    stores: list[StoreHealth] = []
    warnings: list[str] = []

    for store_id in all_store_ids():
        result = await session.execute(
            select(func.max(EventRecord.timestamp)).where(EventRecord.store_id == store_id)
        )
        last_event = result.scalar_one_or_none()
        status = "healthy"
        if last_event is None:
            status = "idle"
        else:
            if last_event.tzinfo is None:
                last_event = last_event.replace(tzinfo=timezone.utc)
            if now - last_event > timedelta(minutes=10):
                status = "stale"
                warnings.append(f"STALE_FEED:{store_id}")

        stores.append(StoreHealth(store_id=store_id, last_event_at=last_event, status=status))

    overall = "healthy"
    if warnings:
        overall = "degraded"
    if not stores:
        overall = "idle"

    return HealthResponse(status=overall, stores=stores, warnings=warnings)

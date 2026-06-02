"""Event ingestion with idempotency and validation."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRecord
from app.models import IngestRequest, IngestResult, StoreEvent


async def ingest_events(session: AsyncSession, payload: IngestRequest) -> IngestResult:
    accepted = 0
    duplicates = 0
    rejected = 0
    errors: list[dict[str, str]] = []

    for raw in payload.events:
        try:
            validated = StoreEvent.model_validate(raw)
        except Exception as exc:
            rejected += 1
            errors.append({"event_id": str(raw.get("event_id", "unknown")), "error": str(exc)})
            continue

        existing = await session.get(EventRecord, validated.event_id)
        if existing:
            duplicates += 1
            continue

        session.add(
            EventRecord(
                event_id=validated.event_id,
                store_id=validated.store_id,
                camera_id=validated.camera_id,
                visitor_id=validated.visitor_id,
                event_type=validated.event_type.value,
                timestamp=validated.timestamp,
                zone_id=validated.zone_id,
                dwell_ms=validated.dwell_ms,
                is_staff=validated.is_staff,
                confidence=validated.confidence,
                metadata_json=validated.metadata.model_dump(),
            )
        )
        try:
            await session.flush()
            accepted += 1
        except IntegrityError:
            await session.rollback()
            duplicates += 1

    await session.commit()
    return IngestResult(accepted=accepted, duplicates=duplicates, rejected=rejected, errors=errors)

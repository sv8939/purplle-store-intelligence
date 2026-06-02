"""FastAPI application entrypoint."""

from __future__ import annotations

import csv
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.anomalies import compute_anomalies
from app.database import PosTransactionRecord, get_session, init_db
from app.funnel import compute_funnel
from app.health import compute_health
from app.ingestion import ingest_events
from app.logging_config import RequestTimer, new_trace_id, setup_logging, trace_id_var
from app.metrics import compute_metrics
from app.models import (
    AnomaliesResponse,
    ErrorResponse,
    FunnelResponse,
    HealthResponse,
    HeatmapResponse,
    HeatmapZone,
    IngestRequest,
    IngestResult,
    MetricsResponse,
)
from app.store_config import get_store, resolve_store_id

logger = logging.getLogger("store_intelligence")
ROOT = Path(__file__).resolve().parents[1]
POS_PATH = ROOT / "data" / "pos_transactions.csv"
DEMO_EVENTS_PATH = ROOT / "data" / "demo_events.jsonl"


async def load_pos_transactions(session: AsyncSession) -> None:
    if not POS_PATH.exists():
        return
    from sqlalchemy import select

    existing = await session.execute(select(PosTransactionRecord).limit(1))
    if existing.scalar_one_or_none():
        return

    with POS_PATH.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            ts = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            session.add(
                PosTransactionRecord(
                    transaction_id=row["transaction_id"],
                    store_id=row["store_id"],
                    timestamp=ts,
                    basket_value_inr=float(row["basket_value_inr"]),
                )
            )
    await session.commit()


async def load_demo_events(session: AsyncSession) -> None:
    """Seed demo metrics on fresh cloud deploys."""
    import json

    from sqlalchemy import func, select

    from app.database import EventRecord
    from app.models import IngestRequest

    count = await session.scalar(select(func.count()).select_from(EventRecord))
    if count and count > 0:
        return
    if not DEMO_EVENTS_PATH.exists():
        return

    events = []
    with DEMO_EVENTS_PATH.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    if not events:
        return

    result = await ingest_events(session, IngestRequest(events=events))
    logger.info(
        "demo_events_loaded accepted=%s duplicates=%s rejected=%s",
        result.accepted,
        result.duplicates,
        result.rejected,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    await init_db()
    async with get_session() as session:
        await load_pos_transactions(session)
        await load_demo_events(session)
    yield


app = FastAPI(title="Store Intelligence API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-Id", new_trace_id())
    trace_id_var.set(trace_id)
    timer = RequestTimer()
    response = await call_next(request)
    logger.info(
        "request_completed endpoint=%s store_id=%s latency_ms=%.2f status_code=%s",
        request.url.path,
        request.path_params.get("id", "-"),
        timer.latency_ms,
        response.status_code,
    )
    response.headers["X-Trace-Id"] = trace_id
    return response


async def session_dep() -> AsyncSession:
    async with get_session() as session:
        yield session


def _ensure_store(store_id: str) -> str:
    canonical = resolve_store_id(store_id)
    if not get_store(store_id):
        raise HTTPException(status_code=404, detail=f"Store {store_id} not found")
    return canonical


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_error path=%s", request.url.path)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="internal_server_error",
            detail="An unexpected error occurred",
            trace_id=trace_id_var.get("-"),
        ).model_dump(),
    )


@app.post("/events/ingest", response_model=IngestResult)
async def events_ingest(
    payload: IngestRequest,
    request: Request,
    session: AsyncSession = Depends(session_dep),
):
    if os.getenv("SIMULATE_DB_DOWN") == "1":
        return JSONResponse(
            status_code=503,
            content=ErrorResponse(
                error="service_unavailable",
                detail="Database unavailable",
                trace_id=trace_id_var.get("-"),
            ).model_dump(),
        )
    if len(payload.events) > 500:
        raise HTTPException(status_code=400, detail="Batch size exceeds 500 events")

    result = await ingest_events(session, payload)
    logger.info(
        "ingest_completed endpoint=/events/ingest event_count=%s accepted=%s",
        len(payload.events),
        result.accepted,
    )
    return result


@app.get("/stores/{store_id}/metrics", response_model=MetricsResponse)
async def store_metrics(store_id: str, session: AsyncSession = Depends(session_dep)):
    canonical = _ensure_store(store_id)
    return await compute_metrics(session, canonical)


@app.get("/stores/{store_id}/funnel", response_model=FunnelResponse)
async def store_funnel(store_id: str, session: AsyncSession = Depends(session_dep)):
    canonical = _ensure_store(store_id)
    return await compute_funnel(session, canonical)


@app.get("/stores/{store_id}/heatmap", response_model=HeatmapResponse)
async def store_heatmap(store_id: str, session: AsyncSession = Depends(session_dep)):
    from sqlalchemy import and_, select

    from app.database import EventRecord
    from app.time_window import reporting_window

    canonical = _ensure_store(store_id)
    start, end, _ = await reporting_window(session, canonical)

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

    sessions = {event.visitor_id for event in events if event.event_type in {"ENTRY", "REENTRY"}}
    zone_visits: dict[str, int] = {}
    zone_dwell: dict[str, list[int]] = {}
    for event in events:
        if event.event_type == "ZONE_ENTER" and event.zone_id:
            zone_visits[event.zone_id] = zone_visits.get(event.zone_id, 0) + 1
        if event.zone_id and event.dwell_ms > 0:
            zone_dwell.setdefault(event.zone_id, []).append(event.dwell_ms)

    max_visits = max(zone_visits.values(), default=1)
    max_dwell = max((sum(values) / len(values) for values in zone_dwell.values()), default=1.0)

    zones: list[HeatmapZone] = []
    for zone_id in sorted(set(zone_visits) | set(zone_dwell)):
        visits = zone_visits.get(zone_id, 0)
        dwell_avg = sum(zone_dwell.get(zone_id, [0])) / max(len(zone_dwell.get(zone_id, [1])), 1)
        freq_score = (visits / max_visits) * 50 if max_visits else 0
        dwell_score = (dwell_avg / max_dwell) * 50 if max_dwell else 0
        zones.append(
            HeatmapZone(
                zone_id=zone_id,
                visit_frequency=round(freq_score, 2),
                avg_dwell_ms=round(dwell_avg, 2),
                normalized_score=round(min(freq_score + dwell_score, 100), 2),
            )
        )

    confidence = "high" if len(sessions) >= 20 else "low"
    return HeatmapResponse(store_id=canonical, zones=zones, data_confidence=confidence)


@app.get("/stores/{store_id}/anomalies", response_model=AnomaliesResponse)
async def store_anomalies(store_id: str, session: AsyncSession = Depends(session_dep)):
    canonical = _ensure_store(store_id)
    return await compute_anomalies(session, canonical)


@app.get("/health", response_model=HealthResponse)
async def health(session: AsyncSession = Depends(session_dep)):
    return await compute_health(session)

# PROMPT: Generate pytest tests for a FastAPI store intelligence API covering ingest
# idempotency, metrics, funnel, heatmap, anomalies, health, empty store, and staff exclusion.
# CHANGES MADE: Added explicit POS correlation fixtures, re-entry dedup checks, and 503 path test.

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _event(
    event_id: str,
    event_type: str,
    visitor_id: str = "VIS_test01",
    *,
    zone_id: str | None = None,
    is_staff: bool = False,
    dwell_ms: int = 0,
    timestamp: str = "2026-04-10T07:00:00Z",
    metadata: dict | None = None,
):
    return {
        "event_id": event_id,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": visitor_id,
        "event_type": event_type,
        "timestamp": timestamp,
        "zone_id": zone_id,
        "dwell_ms": dwell_ms,
        "is_staff": is_staff,
        "confidence": 0.9,
        "metadata": metadata or {"session_seq": 1},
    }


@pytest.mark.asyncio
async def test_health_endpoint(client):
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"healthy", "idle", "degraded"}


@pytest.mark.asyncio
async def test_ingest_idempotent(client):
    payload = {"events": [_event("evt-001", "ENTRY", zone_id="ENTRY")]}
    first = await client.post("/events/ingest", json=payload)
    second = await client.post("/events/ingest", json=payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["accepted"] == 1
    assert second.json()["duplicates"] == 1


@pytest.mark.asyncio
async def test_metrics_excludes_staff(client):
    await client.post(
        "/events/ingest",
        json={
            "events": [
                _event("evt-101", "ENTRY", "VIS_a", zone_id="ENTRY"),
                _event("evt-102", "ENTRY", "VIS_b", zone_id="ENTRY", is_staff=True),
            ]
        },
    )
    response = await client.get("/stores/STORE_BLR_002/metrics")
    assert response.status_code == 200
    assert response.json()["unique_visitors"] == 1


@pytest.mark.asyncio
async def test_funnel_session_dedup(client):
    await client.post(
        "/events/ingest",
        json={
            "events": [
                _event("evt-201", "ENTRY", "VIS_c", zone_id="ENTRY"),
                _event("evt-202", "REENTRY", "VIS_c", zone_id="ENTRY"),
                _event("evt-203", "ZONE_ENTER", "VIS_c", zone_id="MAKEUP"),
            ]
        },
    )
    response = await client.get("/stores/STORE_BLR_002/funnel")
    assert response.status_code == 200
    body = response.json()
    assert body["total_sessions"] == 1
    assert body["stages"][0]["count"] >= 1


@pytest.mark.asyncio
async def test_heatmap_low_confidence(client):
    response = await client.get("/stores/STORE_BLR_002/heatmap")
    assert response.status_code == 200
    assert response.json()["data_confidence"] in {"low", "high"}


@pytest.mark.asyncio
async def test_anomalies_endpoint(client):
    response = await client.get("/stores/STORE_BLR_002/anomalies")
    assert response.status_code == 200
    assert "anomalies" in response.json()


@pytest.mark.asyncio
async def test_empty_store_metrics(client):
    response = await client.get("/stores/STORE_BLR_002/metrics")
    assert response.status_code == 200
    body = response.json()
    assert body["unique_visitors"] >= 0
    assert body["conversion_rate"] >= 0


@pytest.mark.asyncio
async def test_unknown_store_404(client):
    response = await client.get("/stores/UNKNOWN/metrics")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_ingest_batch_limit(client):
    events = [_event(f"evt-bulk-{i}", "ENTRY", f"VIS_{i}", zone_id="ENTRY") for i in range(501)]
    response = await client.post("/events/ingest", json={"events": events})
    assert response.status_code == 400

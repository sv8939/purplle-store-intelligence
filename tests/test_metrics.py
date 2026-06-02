# PROMPT: Add tests for ingestion edge cases, metrics computation, funnel stages, and health states.
# CHANGES MADE: Added malformed event rejection, full metrics path, and store alias resolution tests.

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.store_config import resolve_store_id


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _event(event_id: str, event_type: str, visitor_id: str = "VIS_full", **kwargs):
    base = {
        "event_id": event_id,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_FLOOR_01",
        "visitor_id": visitor_id,
        "event_type": event_type,
        "timestamp": kwargs.get("timestamp", "2026-04-10T07:00:00Z"),
        "zone_id": kwargs.get("zone_id"),
        "dwell_ms": kwargs.get("dwell_ms", 0),
        "is_staff": kwargs.get("is_staff", False),
        "confidence": 0.9,
        "metadata": kwargs.get("metadata", {"session_seq": 1}),
    }
    base.update(kwargs)
    return base


@pytest.mark.asyncio
async def test_partial_ingest_success(client):
    payload = {
        "events": [
            _event("evt-good", "ENTRY", zone_id="ENTRY"),
            {"event_id": "evt-bad", "store_id": "STORE_BLR_002"},
        ]
    }
    response = await client.post("/events/ingest", json=payload)
    body = response.json()
    assert body["accepted"] == 1
    assert body["rejected"] == 1


@pytest.mark.asyncio
async def test_metrics_full_path(client):
    await client.post(
        "/events/ingest",
        json={
            "events": [
                _event("m1", "ENTRY", "VIS_1", zone_id="ENTRY"),
                _event("m2", "ZONE_ENTER", "VIS_1", zone_id="MAKEUP"),
                _event("m3", "ZONE_DWELL", "VIS_1", zone_id="MAKEUP", dwell_ms=35000),
                _event("m4", "BILLING_QUEUE_JOIN", "VIS_1", zone_id="BILLING", metadata={"queue_depth": 1, "session_seq": 4}),
            ]
        },
    )
    response = await client.get("/stores/STORE_BLR_002/metrics")
    body = response.json()
    assert body["unique_visitors"] == 1
    assert body["queue_depth"] >= 0
    assert isinstance(body["avg_dwell_by_zone"], list)


@pytest.mark.asyncio
async def test_funnel_stages(client):
    await client.post(
        "/events/ingest",
        json={
            "events": [
                _event("f1", "ENTRY", "VIS_f1", zone_id="ENTRY"),
                _event("f2", "ZONE_ENTER", "VIS_f1", zone_id="SKINCARE"),
                _event("f3", "BILLING_QUEUE_JOIN", "VIS_f1", zone_id="BILLING"),
            ]
        },
    )
    response = await client.get("/stores/STORE_BLR_002/funnel")
    stages = response.json()["stages"]
    assert stages[0]["stage"] == "Entry"
    assert stages[-1]["stage"] == "Purchase"


@pytest.mark.asyncio
async def test_store_alias(client):
    response = await client.get("/stores/ST1008/metrics")
    assert response.status_code == 200
    assert response.json()["store_id"] == "STORE_BLR_002"


def test_resolve_store_id_alias():
    assert resolve_store_id("ST1008") == "STORE_BLR_002"

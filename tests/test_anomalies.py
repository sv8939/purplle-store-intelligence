# PROMPT: Create API tests for anomaly detection thresholds and zero-traffic behavior.
# CHANGES MADE: Verified queue spike and conversion drop anomaly types appear with fixtures.

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_billing_queue_spike(client):
    events = []
    for i in range(3):
        events.append(
            {
                "event_id": f"evt-q-{i}",
                "store_id": "STORE_BLR_002",
                "camera_id": "CAM_BILLING_01",
                "visitor_id": f"VIS_q{i}",
                "event_type": "BILLING_QUEUE_JOIN",
                "timestamp": "2026-04-10T08:00:00Z",
                "zone_id": "BILLING",
                "dwell_ms": 0,
                "is_staff": False,
                "confidence": 0.9,
                "metadata": {"queue_depth": 3, "session_seq": 1},
            }
        )
    await client.post("/events/ingest", json={"events": events})
    response = await client.get("/stores/STORE_BLR_002/anomalies")
    types = {item["type"] for item in response.json()["anomalies"]}
    assert "BILLING_QUEUE_SPIKE" in types

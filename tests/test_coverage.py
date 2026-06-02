# PROMPT: Tests for reporting window fallback, health warnings, and ingestion duplicates.
# CHANGES MADE: Added latest-day fallback coverage and stale feed warning path.

from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import insert

from app.database import EventRecord, PosTransactionRecord, get_session
from app.main import app
from app.time_window import reporting_window


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_reporting_window_fallback():
    async with get_session() as session:
        start, end, report_date = await reporting_window(session, "STORE_BLR_002")
        assert start < end
        assert report_date is not None


@pytest.mark.asyncio
async def test_health_stale_warning(client):
    stale_time = datetime.now(timezone.utc) - timedelta(minutes=30)
    async with get_session() as session:
        await session.execute(
            insert(EventRecord).values(
                event_id="stale-evt-1",
                store_id="STORE_BLR_002",
                camera_id="CAM_ENTRY_01",
                visitor_id="VIS_stale",
                event_type="ENTRY",
                timestamp=stale_time,
                zone_id="ENTRY",
                dwell_ms=0,
                is_staff=False,
                confidence=0.9,
                metadata_json={},
            )
        )
        await session.commit()

    response = await client.get("/health")
    body = response.json()
    assert any("STALE_FEED" in warning for warning in body["warnings"])


@pytest.mark.asyncio
async def test_conversion_with_pos(client):
    billing_time = datetime(2026, 4, 10, 6, 50, 0, tzinfo=timezone.utc)
    txn_time = datetime(2026, 4, 10, 6, 52, 0, tzinfo=timezone.utc)
    async with get_session() as session:
        await session.execute(
            insert(PosTransactionRecord).values(
                transaction_id="TXN_TEST_001",
                store_id="STORE_BLR_002",
                timestamp=txn_time,
                basket_value_inr=999.0,
            )
        )
        await session.commit()

    await client.post(
        "/events/ingest",
        json={
            "events": [
                {
                    "event_id": "conv-1",
                    "store_id": "STORE_BLR_002",
                    "camera_id": "CAM_BILLING_01",
                    "visitor_id": "VIS_buyer",
                    "event_type": "ZONE_ENTER",
                    "timestamp": billing_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "zone_id": "BILLING",
                    "dwell_ms": 0,
                    "is_staff": False,
                    "confidence": 0.9,
                    "metadata": {"session_seq": 1},
                },
                {
                    "event_id": "conv-2",
                    "store_id": "STORE_BLR_002",
                    "camera_id": "CAM_ENTRY_01",
                    "visitor_id": "VIS_buyer",
                    "event_type": "ENTRY",
                    "timestamp": "2026-04-10T06:45:00Z",
                    "zone_id": "ENTRY",
                    "dwell_ms": 0,
                    "is_staff": False,
                    "confidence": 0.9,
                    "metadata": {"session_seq": 1},
                },
            ]
        },
    )
    metrics = await client.get("/stores/STORE_BLR_002/metrics")
    assert metrics.json()["converted_visitors"] >= 1

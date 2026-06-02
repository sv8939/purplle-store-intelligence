# PROMPT: Unit tests for event emission helpers and tracker session behavior.
# CHANGES MADE: Added frame timestamp and staff classification coverage.

from datetime import timezone

from pipeline.emit import CLIP_START, build_event, frame_to_timestamp
from pipeline.tracker import SessionTracker


def test_frame_to_timestamp():
    ts = frame_to_timestamp(150, fps=15.0)
    assert ts.tzinfo == timezone.utc
    assert ts > CLIP_START


def test_build_event_schema():
    event = build_event(
        store_id="STORE_BLR_002",
        camera_id="CAM_ENTRY_01",
        visitor_id="VIS_x",
        event_type="ENTRY",
        frame_idx=0,
        fps=15.0,
        zone_id="ENTRY",
    )
    assert event["event_type"] == "ENTRY"
    assert event["store_id"] == "STORE_BLR_002"


def test_tracker_staff_by_billing_dwell():
    tracker = SessionTracker()
    tracker.register_track(1, 0)
    for i in range(901):
        tracker.classify_staff_by_billing_dwell(1, True)
    assert tracker.tracks[1].is_staff is True


def test_tracker_reentry():
    tracker = SessionTracker()
    tracker.register_track(7, 100)
    tracker.close_session(7, 200)
    assert tracker.maybe_reentry(7, 250) is True

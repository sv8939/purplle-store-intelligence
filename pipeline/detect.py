"""Main detection + tracking pipeline for CCTV clips."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

from pipeline.emit import build_event, write_jsonl
from pipeline.tracker import SessionTracker
from pipeline.zones import crossed_entry_line, zone_for_point

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("pipeline")

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_PATH = ROOT / "data" / "store_layout.json"
DEFAULT_CCTV_DIR = Path("/Users/admin/Downloads/CCTV Footage-20260529T160731Z-3-00144614ea")


def load_layout() -> dict:
    with LAYOUT_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def resolve_cctv_dir(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    extracted = ROOT / "data" / "cctv" / "CCTV Footage"
    if extracted.exists():
        return extracted
    if DEFAULT_CCTV_DIR.exists():
        return DEFAULT_CCTV_DIR
    zip_path = Path("/Users/admin/Downloads/CCTV Footage-20260529T160731Z-3-00144614ea.zip")
    if zip_path.exists():
        import zipfile

        target = ROOT / "data" / "cctv"
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(target)
        return target / "CCTV Footage"
    raise FileNotFoundError("CCTV footage not found. Set --cctv-dir to extracted clips.")


def process_camera(
    *,
    video_path: Path,
    store_id: str,
    camera_id: str,
    camera_role: str,
    zone_polygons: dict,
    model: YOLO,
    frame_stride: int,
    max_frames: int | None,
) -> list[dict]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)
    tracker = SessionTracker()
    byte_tracker = sv.ByteTrack()
    events: list[dict] = []
    frame_idx = 0
    processed = 0
    billing_count = 0

    entry_line = zone_polygons.get("entry_line")
    inbound_side = zone_polygons.get("entry_inbound_side", "top")

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_idx % frame_stride != 0:
            frame_idx += 1
            continue
        if max_frames is not None and processed >= max_frames:
            break

        results = model(frame, verbose=False, classes=[0])[0]
        detections = sv.Detections.from_ultralytics(results)
        detections = detections[detections.confidence > 0.35]
        tracked = byte_tracker.update_with_detections(detections)

        billing_count = 0
        for xyxy, track_id, conf in zip(tracked.xyxy, tracked.tracker_id, tracked.confidence):
            if track_id is None:
                continue
            tid = int(track_id)
            x1, y1, x2, y2 = xyxy
            cx = ((x1 + x2) / 2) / width
            cy = ((y1 + y2) / 2) / height
            state = tracker.register_track(tid, frame_idx)
            tracker.update_position(tid, cx, cy, frame_idx)

            if tracker.classify_staff_by_uniform(frame, (x1, y1, x2, y2)):
                tracker.mark_staff(tid)

            zone_id = zone_for_point(cx, cy, zone_polygons)
            if zone_id == "BILLING":
                billing_count += 1

            tracker.classify_staff_by_billing_dwell(tid, zone_id == "BILLING")

            if camera_role == "entry" and entry_line and len(state.positions) >= 2:
                _, prev_y, _ = state.positions[-2]
                crossing = crossed_entry_line(prev_y, cy, entry_line, inbound_side)
                if crossing == "ENTRY":
                    is_reentry = tracker.maybe_reentry(tid, frame_idx)
                    state.session_seq += 1
                    events.append(
                        build_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type="REENTRY" if is_reentry else "ENTRY",
                            frame_idx=frame_idx,
                            fps=fps,
                            zone_id="ENTRY",
                            is_staff=state.is_staff,
                            confidence=float(conf),
                            metadata={"session_seq": state.session_seq},
                        )
                    )
                elif crossing == "EXIT":
                    state.session_seq += 1
                    events.append(
                        build_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type="EXIT",
                            frame_idx=frame_idx,
                            fps=fps,
                            zone_id="ENTRY",
                            is_staff=state.is_staff,
                            confidence=float(conf),
                            metadata={"session_seq": state.session_seq},
                        )
                    )
                    tracker.close_session(tid, frame_idx)

            if zone_id and zone_id != state.current_zone:
                if state.current_zone:
                    exit_type = "ZONE_EXIT"
                    if state.current_zone == "BILLING" and state.billing_joined:
                        exit_type = "BILLING_QUEUE_ABANDON"
                        state.billing_joined = False
                    state.session_seq += 1
                    events.append(
                        build_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type=exit_type,
                            frame_idx=frame_idx,
                            fps=fps,
                            zone_id=state.current_zone,
                            is_staff=state.is_staff,
                            confidence=float(conf),
                            metadata={"session_seq": state.session_seq},
                        )
                    )
                state.current_zone = zone_id
                state.zone_enter_at = frame_idx
                state.last_dwell_emit = frame_idx
                state.session_seq += 1
                event_type = "ZONE_ENTER"
                metadata = {"session_seq": state.session_seq}
                if camera_role == "entry" and zone_id == "ENTRY" and not state.has_entered:
                    is_reentry = tracker.maybe_reentry(tid, frame_idx)
                    event_type = "REENTRY" if is_reentry else "ENTRY"
                    state.has_entered = True
                if zone_id == "BILLING" and billing_count > 1:
                    event_type = "BILLING_QUEUE_JOIN"
                    metadata["queue_depth"] = max(billing_count - 1, 0)
                    state.billing_joined = True
                events.append(
                    build_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=state.visitor_id,
                        event_type=event_type,
                        frame_idx=frame_idx,
                        fps=fps,
                        zone_id=zone_id,
                        is_staff=state.is_staff,
                        confidence=float(conf),
                        metadata=metadata,
                    )
                )

            if state.current_zone and state.zone_enter_at is not None:
                dwell_frames = frame_idx - state.last_dwell_emit
                dwell_seconds = dwell_frames / fps
                if dwell_seconds >= 30:
                    state.session_seq += 1
                    sku = None
                    if state.current_zone in {"SKINCARE", "MAKEUP", "HAIR", "FRAGRANCE", "PERSONAL_CARE"}:
                        sku = state.current_zone
                    events.append(
                        build_event(
                            store_id=store_id,
                            camera_id=camera_id,
                            visitor_id=state.visitor_id,
                            event_type="ZONE_DWELL",
                            frame_idx=frame_idx,
                            fps=fps,
                            zone_id=state.current_zone,
                            dwell_ms=int(dwell_seconds * 1000),
                            is_staff=state.is_staff,
                            confidence=float(conf),
                            metadata={"sku_zone": sku, "session_seq": state.session_seq},
                        )
                    )
                    state.last_dwell_emit = frame_idx

        frame_idx += 1
        processed += 1

    cap.release()
    logger.info("Processed %s frames from %s -> %s events", processed, video_path.name, len(events))
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Run store intelligence detection pipeline")
    parser.add_argument("--cctv-dir", default=None, help="Path to extracted CCTV Footage folder")
    parser.add_argument("--output", default=str(ROOT / "output" / "events" / "all_events.jsonl"))
    parser.add_argument("--model", default="yolov8n.pt", help="Ultralytics model weights")
    parser.add_argument("--frame-stride", type=int, default=5, help="Process every Nth frame")
    parser.add_argument("--max-frames", type=int, default=None, help="Limit frames per camera (dev)")
    args = parser.parse_args()

    layout = load_layout()
    store = layout["stores"][0]
    store_id = store["store_id"]
    cctv_dir = resolve_cctv_dir(args.cctv_dir)

    logger.info("Loading model %s", args.model)
    model = YOLO(args.model)

    all_events: list[dict] = []
    for camera in store["cameras"]:
        video_path = cctv_dir / camera["source_file"]
        if not video_path.exists():
            logger.warning("Missing video: %s", video_path)
            continue
        zone_polygons = store["zone_polygons"].get(camera["camera_id"], {})
        events = process_camera(
            video_path=video_path,
            store_id=store_id,
            camera_id=camera["camera_id"],
            camera_role=camera["role"],
            zone_polygons=zone_polygons,
            model=model,
            frame_stride=args.frame_stride,
            max_frames=args.max_frames,
        )
        all_events.extend(events)

    output_path = Path(args.output)
    write_jsonl(all_events, output_path)
    logger.info("Wrote %s total events to %s", len(all_events), output_path)


if __name__ == "__main__":
    main()

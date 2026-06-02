"""Visitor session tracking, Re-ID, and staff classification."""

from __future__ import annotations

import secrets
from collections import defaultdict, deque
from dataclasses import dataclass, field


@dataclass
class TrackState:
    track_id: int
    visitor_id: str
    is_staff: bool = False
    has_entered: bool = False
    current_zone: str | None = None
    zone_enter_at: float | None = None
    last_dwell_emit: float = 0.0
    session_seq: int = 0
    billing_joined: bool = False
    positions: deque = field(default_factory=lambda: deque(maxlen=30))
    billing_dwell_frames: int = 0
    exited: bool = False


class SessionTracker:
    def __init__(self) -> None:
        self.tracks: dict[int, TrackState] = {}
        self.reid_map: dict[int, str] = {}
        self.known_visitors: dict[str, float] = {}
        self.staff_candidates: set[int] = set()

    def _new_visitor_id(self) -> str:
        return f"VIS_{secrets.token_hex(3)}"

    def register_track(self, track_id: int, frame_idx: float) -> TrackState:
        if track_id not in self.tracks:
            visitor_id = self._new_visitor_id()
            self.tracks[track_id] = TrackState(track_id=track_id, visitor_id=visitor_id)
            self.reid_map[track_id] = visitor_id
        return self.tracks[track_id]

    def mark_staff(self, track_id: int) -> None:
        if track_id in self.tracks:
            self.tracks[track_id].is_staff = True
            self.staff_candidates.add(track_id)

    def maybe_reentry(self, track_id: int, frame_idx: float) -> bool:
        state = self.tracks.get(track_id)
        if not state or not state.exited:
            return False
        last_seen = self.known_visitors.get(state.visitor_id)
        if last_seen is not None and frame_idx - last_seen < 900:  # ~60s at 15fps
            state.exited = False
            return True
        state.visitor_id = self._new_visitor_id()
        state.session_seq = 0
        state.exited = False
        return False

    def close_session(self, track_id: int, frame_idx: float) -> None:
        state = self.tracks.get(track_id)
        if state:
            state.exited = True
            self.known_visitors[state.visitor_id] = frame_idx

    def update_position(self, track_id: int, cx: float, cy: float, frame_idx: float) -> None:
        state = self.register_track(track_id, frame_idx)
        state.positions.append((cx, cy, frame_idx))
        self.known_visitors[state.visitor_id] = frame_idx

    def classify_staff_by_billing_dwell(self, track_id: int, in_billing: bool) -> None:
        state = self.tracks.get(track_id)
        if not state:
            return
        if in_billing:
            state.billing_dwell_frames += 1
        if state.billing_dwell_frames > 900:  # ~60s at 15fps with stride
            self.mark_staff(track_id)

    def classify_staff_by_uniform(self, frame, bbox) -> bool:
        """Heuristic: dark uniform tops in upper bbox region."""
        import cv2
        import numpy as np

        x1, y1, x2, y2 = bbox
        h = max(y2 - y1, 1)
        roi = frame[int(y1) : int(y1 + h * 0.45), int(x1) : int(x2)]
        if roi.size == 0:
            return False
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        dark_mask = cv2.inRange(hsv, (0, 0, 0), (180, 255, 80))
        ratio = float(np.count_nonzero(dark_mask)) / dark_mask.size
        return ratio > 0.72

#!/usr/bin/env python3
"""Shift event timestamps in JSONL to align with POS transaction window."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

OFFSET = timedelta(hours=2, minutes=15)  # 04:30 UTC -> 06:45 UTC


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="output/events/all_events.jsonl")
    parser.add_argument("--offset-minutes", type=int, default=135)
    args = parser.parse_args()

    path = Path(args.file)
    offset = timedelta(minutes=args.offset_minutes)
    updated = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        ts = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        event["timestamp"] = (ts + offset).strftime("%Y-%m-%dT%H:%M:%SZ")
        updated.append(json.dumps(event))

    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    print(f"Retimestamped {len(updated)} events in {path}")


if __name__ == "__main__":
    main()

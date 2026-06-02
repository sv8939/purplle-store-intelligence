#!/usr/bin/env python3
"""Ingest pipeline JSONL events into the running API."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILE = ROOT / "output" / "events" / "all_events.jsonl"
API_URL = "http://localhost:8000/events/ingest"
BATCH_SIZE = 500


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--api-url", default=API_URL)
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"No events file at {path}; skipping ingest")
        return

    events = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))

    if not events:
        print("No events to ingest")
        return

    with httpx.Client(timeout=60.0) as client:
        for idx in range(0, len(events), BATCH_SIZE):
            batch = events[idx : idx + BATCH_SIZE]
            response = client.post(args.api_url, json={"events": batch})
            response.raise_for_status()
            result = response.json()
            print(
                f"Batch {idx // BATCH_SIZE + 1}: accepted={result['accepted']} "
                f"duplicates={result['duplicates']} rejected={result['rejected']}"
            )


if __name__ == "__main__":
    main()

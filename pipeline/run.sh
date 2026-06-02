#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

python scripts/transform_pos.py
python -m pipeline.detect "$@"
python scripts/ingest_events.py --file output/events/all_events.jsonl

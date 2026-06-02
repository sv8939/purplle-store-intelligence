# Store Intelligence System — Architecture

## Overview

This system converts raw Purplle Brigade Bangalore CCTV footage into structured behavioral events and serves real-time store analytics through a production-style REST API.

```
CCTV (5 cameras) → YOLOv8 + ByteTrack → Zone/Session Logic → JSONL Events
                                                              ↓
POS CSV ───────────────────────────────────────────→ FastAPI + SQLite → Dashboard
```

## Components

### Detection Pipeline (`pipeline/`)

- **YOLOv8n** for person detection (class 0, confidence ≥ 0.35)
- **ByteTrack** (via `supervision`) for multi-object tracking
- **Zone polygons** per camera from `data/store_layout.json` (normalized 0–1 coordinates)
- **Entry line crossing** on `CAM_ENTRY_01` for ENTRY/EXIT/REENTRY
- **Staff heuristics**: dark-uniform color ratio + long billing-zone dwell
- **Event emission** to JSONL with ISO-8601 UTC timestamps aligned to 10:00 IST store open

### Intelligence API (`app/`)

- **FastAPI** async service with SQLite persistence
- Idempotent batch ingest (`POST /events/ingest`, max 500)
- Session-based funnel (no double-count on REENTRY)
- POS correlation: visitor in billing zone within 5 minutes before transaction → converted
- Anomaly rules: queue spike, conversion drop vs baseline, dead zones, zero traffic
- Structured logging with `trace_id`, endpoint, latency, status

### Data Layer

| File | Purpose |
|------|---------|
| `data/store_layout.json` | Store, cameras, zones, polygons |
| `data/pos_transactions.csv` | Transformed from Brigade POS export |
| `data/sample_events.jsonl` | Schema reference examples |

## AI-Assisted Decisions

1. **Model selection**: AI suggested RT-DETR for accuracy; I chose YOLOv8n for CPU-friendly batch processing on 5×20-min clips within hackathon time. Trade-off: slightly lower accuracy but predictable runtime on laptop hardware.

2. **Staff detection**: AI suggested training a uniform classifier. I overrode with HSV dark-region heuristic + billing dwell time — faster to ship, documentable, and sufficient for excluding obvious staff from customer metrics.

3. **Storage**: AI suggested PostgreSQL + Redis. I chose SQLite for zero-ops docker deployment while keeping async SQLAlchemy so PostgreSQL is a one-line swap for production.

## Deployment

```bash
docker compose up --build
```

API available at `http://localhost:8000`. Health check: `GET /health`.

## North Star

Every design choice supports **offline store conversion rate** accuracy and actionability — from detection quality (visitor counts) to API endpoints (funnel drop-offs, queue anomalies).

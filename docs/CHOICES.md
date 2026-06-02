# Engineering Choices

## 1. Detection Model: YOLOv8n + ByteTrack

**Options considered**
- YOLOv8n / YOLOv8s — fast, well-documented, CPU viable
- RT-DETR — higher accuracy, heavier
- MediaPipe — lightweight but weaker in crowded scenes

**AI suggestion**: Start with YOLOv8s and upgrade if recall is low on billing queue occlusion.

**What I chose**: YOLOv8n with ByteTrack, `frame_stride=5` for throughput.

**Why**: Five 1080p clips (~20 min each) must process on consumer hardware during the hackathon. YOLOv8n gives acceptable person detection; ByteTrack handles group entry separation better than centroid-only tracking. I accept lower mAP on partial occlusion rather than risk not finishing the pipeline.

---

## 2. Event Schema Design

**Options considered**
- Flat CSV events — simple but poor for nested metadata
- Full protobuf stream — production-grade but overkill for MVP
- JSONL with typed catalogue — matches challenge spec exactly

**AI suggestion**: Add `track_id` and `bbox` to every event for auditability.

**What I chose**: Strict challenge schema with `metadata.queue_depth`, `metadata.sku_zone`, `metadata.session_seq`.

**Why**: Evaluators score schema compliance and downstream API queries. Extra fields would break harness validators. Session sequence in metadata enables funnel ordering without reprocessing raw video.

---

## 3. API Architecture: FastAPI + SQLite + async ingest

**Options considered**
- FastAPI + PostgreSQL + Kafka — production-realistic, heavy setup
- Flask + in-memory dict — fast hack, fails persistence/idempotency tests
- FastAPI + SQLite + batch ingest — balanced

**AI suggestion**: Separate ingest worker and read replica.

**What I chose**: Single FastAPI service, async SQLAlchemy, SQLite file volume in Docker.

**Why**: Meets `docker compose up` acceptance gate with no external dependencies. Idempotency via `event_id` primary key. `time_window.py` auto-selects the latest day with events so metrics work for April 10 footage even when queried later.

---

## Conversion Logic

A visitor is **converted** when they appear in the `BILLING` zone within **5 minutes before** a POS transaction timestamp for the same store. No customer ID exists in POS data — time-window correlation only, as specified.

## Staff Exclusion

Events with `is_staff=true` are excluded from visitor counts, funnel stages, and heatmap calculations but still stored for audit.

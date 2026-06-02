# Purplle Store Intelligence System

End-to-end AI pipeline: **raw CCTV → person detection → behavioral events → analytics API → dashboard**.

Built for Purplle Tech Challenge 2026 Round 2 (Brigade Bangalore Store).

---

# Architecture

```text
CCTV (5 Cameras)
       ↓
YOLOv8 + ByteTrack
       ↓
Zone & Session Logic
       ↓
JSONL Events
       ↓
FastAPI + SQLite
       ↓
Streamlit Dashboard
```

---

# Features

* YOLOv8 person detection
* ByteTrack multi-object tracking
* Session tracking and re-entry handling
* Zone analytics and dwell time calculation
* Conversion funnel analysis
* POS transaction correlation
* Heatmap generation
* Queue monitoring
* Anomaly detection
* FastAPI REST API
* Streamlit dashboard
* Dockerized deployment

---

# Project Structure

```text
app/                 FastAPI analytics service
pipeline/            Detection and event generation
dashboard/           Streamlit dashboard
scripts/             Utility scripts
data/                Store layouts and POS data
docs/                Design documentation
tests/               Test suite
output/              Generated events
```

---

# Prerequisites

* Python 3.10
* Docker Desktop
* Git

---

# Windows Quick Start

## Clone Repository

```powershell
git clone <repo-url>
cd store-intelligence
```

## Create Virtual Environment

```powershell
python -m venv venv
venv\Scripts\activate
```

## Install Dependencies

```powershell
pip install -r requirements.txt
```

---

# Prepare POS Data

```powershell
python scripts\transform_pos.py
```

Expected Output:

```text
Wrote 24 transactions to data\pos_transactions.csv
```

---

# Run Detection Pipeline

Development mode:

```powershell
python -m pipeline.detect --cctv-dir data --max-frames 200
```

Full processing:

```powershell
python -m pipeline.detect --cctv-dir data
```

Generated events:

```text
output/events/all_events.jsonl
```

---

# Ingest Events

```powershell
python scripts\ingest_events.py --file output\events\all_events.jsonl
```

Expected:

```text
accepted=52 duplicates=0 rejected=0
```

---

# Run Locally

## Start API

```powershell
python -m uvicorn app.main:app --reload
```

API:

```text
http://localhost:8000/docs
```

---

## Start Dashboard

```powershell
streamlit run dashboard\app.py
```

Dashboard:

```text
http://localhost:8501
```

---

# Docker Deployment

Start entire system:

```powershell
docker compose up --build
```

This launches:

| Service             | URL                        |
| ------------------- | -------------------------- |
| FastAPI API         | http://localhost:8000      |
| Swagger Docs        | http://localhost:8000/docs |
| Streamlit Dashboard | http://localhost:8501      |

Stop:

```powershell
docker compose down
```

---

# API Endpoints

| Method | Endpoint               | Description         |
| ------ | ---------------------- | ------------------- |
| POST   | /events/ingest         | Batch ingest events |
| GET    | /stores/{id}/metrics   | Store metrics       |
| GET    | /stores/{id}/funnel    | Conversion funnel   |
| GET    | /stores/{id}/heatmap   | Zone heatmap        |
| GET    | /stores/{id}/anomalies | Store anomalies     |
| GET    | /health                | Service health      |

---

# Camera Mapping

| Video     | Camera ID      | Purpose      |
| --------- | -------------- | ------------ |
| CAM 1.mp4 | CAM_ENTRY_01   | Entry / Exit |
| CAM 2.mp4 | CAM_FLOOR_01   | Main Floor   |
| CAM 3.mp4 | CAM_FLOOR_02   | Main Floor   |
| CAM 4.mp4 | CAM_BILLING_01 | Billing      |
| CAM 5.mp4 | CAM_BILLING_02 | Billing      |

---

# Testing

```powershell
pytest -v
```

Expected:

```text
26 passed
```

---

# Store Information

Store ID:

```text
STORE_BLR_002
```

POS Alias:

```text
ST1008
```

---

# Documentation

* docs/DESIGN.md
* docs/CHOICES.md

---

# Dashboard Preview

Add screenshots here before submission.

Example:

```markdown
![Dashboard](docs/screenshots/dashboard.png)
```

---

# Notes

* SQLite used for zero-configuration deployment.
* FastAPI uses async SQLAlchemy.
* Dashboard communicates with API through Docker network when containerized.
* PostgreSQL migration requires minimal code changes due to SQLAlchemy abstraction.

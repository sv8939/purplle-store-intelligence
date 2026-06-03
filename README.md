# Purplle Store Intelligence System

AI-powered retail analytics platform that transforms raw CCTV footage into actionable business insights through computer vision, event processing, analytics APIs, and interactive dashboards.

Built for **Purplle Tech Challenge 2026 – Round 2 (Brigade Bangalore Store)**.

---

## Live Demo

### Dashboard

https://purplle-store-dashboard.onrender.com

### API Documentation

https://purplle-store-api.onrender.com/docs

### Source Code

https://github.com/sv8939/purplle-store-intelligence

---

## Overview

This system processes multi-camera retail store footage and generates business intelligence metrics such as:

* Visitor count
* Conversion rate
* Zone dwell time
* Queue depth
* Customer funnel analytics
* Heatmaps
* Behavioral anomaly detection

---

## System Architecture

```text
CCTV Footage (5 Cameras)
          │
          ▼
YOLOv8 Person Detection
          │
          ▼
ByteTrack Multi-Object Tracking
          │
          ▼
Session & Zone Logic
          │
          ▼
Behavioral Events (JSONL)
          │
          ▼
FastAPI Analytics Service
          │
          ▼
SQLite Database
          │
          ▼
Streamlit Dashboard
```

---

## Technology Stack

### Computer Vision

* YOLOv8
* ByteTrack
* OpenCV
* NumPy

### Backend

* FastAPI
* SQLAlchemy
* SQLite
* Pydantic

### Dashboard

* Streamlit
* Plotly
* Pandas

### Deployment

* Docker
* Docker Compose
* Render

---

## Features

### Vision Pipeline

* Person detection using YOLOv8
* Multi-object tracking using ByteTrack
* Multi-camera event generation
* Session tracking
* Re-entry detection

### Retail Analytics

* Unique visitor counting
* Conversion funnel analysis
* Zone dwell time analysis
* Queue monitoring
* Heatmap generation
* Purchase correlation
* Behavioral anomaly detection

### Platform

* REST API
* Interactive dashboard
* Dockerized deployment
* Cloud deployment on Render

---

## Project Structure

```text
.
├── app/                  # FastAPI backend
├── pipeline/             # Detection & tracking pipeline
├── dashboard/            # Streamlit dashboard
├── scripts/              # Utility scripts
├── tests/                # Test suite
├── docs/                 # Documentation
├── data/                 # Store layouts & sample data
├── output/               # Generated events
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## Store Configuration

### Store ID

```text
STORE_BLR_002
```

### POS Alias

```text
ST1008
```

---

## Camera Mapping

| Video     | Camera ID      | Purpose      |
| --------- | -------------- | ------------ |
| CAM 1.mp4 | CAM_ENTRY_01   | Entry / Exit |
| CAM 2.mp4 | CAM_FLOOR_01   | Main Floor   |
| CAM 3.mp4 | CAM_FLOOR_02   | Main Floor   |
| CAM 4.mp4 | CAM_BILLING_01 | Billing      |
| CAM 5.mp4 | CAM_BILLING_02 | Billing      |

---

## Local Setup

### Prerequisites

* Python 3.10+
* Git
* Docker Desktop

### Clone Repository

```powershell
git clone https://github.com/sv8939/purplle-store-intelligence.git
cd purplle-store-intelligence
```

### Create Virtual Environment

```powershell
python -m venv venv
venv\Scripts\activate
```

### Install Dependencies

```powershell
pip install -r requirements.txt
```

---

## Prepare POS Data

```powershell
python scripts\transform_pos.py
```

Expected output:

```text
Wrote 24 transactions to data\pos_transactions.csv
```

---

## Run Detection Pipeline

Development Mode:

```powershell
python -m pipeline.detect --cctv-dir data --max-frames 200
```

Full Processing:

```powershell
python -m pipeline.detect --cctv-dir data
```

Generated events:

```text
output/events/all_events.jsonl
```

---

## Ingest Events

```powershell
python scripts\ingest_events.py --file output\events\all_events.jsonl
```

Expected:

```text
accepted=52 duplicates=0 rejected=0
```

---

## Run API

```powershell
python -m uvicorn app.main:app --reload
```

API Docs:

```text
http://localhost:8000/docs
```

---

## Run Dashboard

```powershell
streamlit run dashboard\app.py
```

Dashboard:

```text
http://localhost:8501
```

---

## Docker Deployment

Build and run the entire platform:

```powershell
docker compose up --build
```

Services:

| Service     | URL                        |
| ----------- | -------------------------- |
| FastAPI API | http://localhost:8000      |
| API Docs    | http://localhost:8000/docs |
| Dashboard   | http://localhost:8501      |

Stop services:

```powershell
docker compose down
```

---

## REST API Endpoints

| Method | Endpoint               | Description        |
| ------ | ---------------------- | ------------------ |
| POST   | /events/ingest         | Ingest event batch |
| GET    | /stores/{id}/metrics   | Store metrics      |
| GET    | /stores/{id}/funnel    | Conversion funnel  |
| GET    | /stores/{id}/heatmap   | Zone heatmap       |
| GET    | /stores/{id}/anomalies | Anomaly detection  |
| GET    | /health                | Health check       |

---

## Testing

Run tests:

```powershell
pytest -v
```

Expected result:

```text
26 passed
```

---

## Deployment

### API

https://purplle-store-api.onrender.com/docs

### Dashboard

https://purplle-store-dashboard.onrender.com

### GitHub Repository

https://github.com/sv8939/purplle-store-intelligence

---

## Documentation

* docs/DESIGN.md
* docs/CHOICES.md

---

## Dashboard Preview

### Dashboard Home

![Dashboard](image.png)

---

## Future Improvements

* PostgreSQL support
* Real-time Kafka event streaming
* Multi-store analytics
* Advanced customer segmentation
* Staff utilization analytics
* Real-time alerting

---

## Notes

* SQLite is used for lightweight deployment.
* FastAPI uses asynchronous SQLAlchemy.
* Dashboard communicates with the API through environment-configured endpoints.
* Docker Compose runs the complete stack locally.
* Cloud deployment is hosted on Render using Docker containers.

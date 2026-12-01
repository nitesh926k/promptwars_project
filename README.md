<div align="center">
  <img src="frontend/public/sentinel-logo.jpg" alt="SENTINEL Official Logo" width="140" />
  <h1>SENTINEL</h1>
  <p><strong>SENTINEL AI — Agentic Disaster Intelligence Platform</strong></p>
  <p><em>"See the Risk. Prioritise the Response."</em></p>

  <p>
    <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=070d18" alt="React 19" />
    <img src="https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
    <img src="https://img.shields.io/badge/FastAPI-Python%203.12%2B-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Google%20Gemini-3.8%20Flash-4285F4?style=flat-square&logo=google&logoColor=white" alt="Google Gemini" />
    <img src="https://img.shields.io/badge/OpenCV-CPU%20Vision-5C3EE8?style=flat-square&logo=opencv&logoColor=white" alt="OpenCV" />
    <img src="https://img.shields.io/badge/Leaflet-OpenStreetMap-199900?style=flat-square&logo=leaflet&logoColor=white" alt="Leaflet" />
  </p>
</div>

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Problem Statement](#2-problem-statement)
3. [Our Solution](#3-our-solution)
4. [Key Features](#4-key-features)
5. [How It Works & Architecture](#5-how-it-works--architecture)
6. [Technology Stack](#6-technology-stack)
7. [Project Structure](#7-project-structure)
8. [Installation and Local Setup](#8-installation-and-local-setup)
9. [Environment Variables](#9-environment-variables)
10. [How to Use](#10-how-to-use)
11. [Deployment](#11-deployment)
12. [Testing](#12-testing)
13. [Limitations and Future Scope](#13-limitations-and-future-scope)
14. [Team and Acknowledgements](#14-team-and-acknowledgements)

---

## 1. Introduction

**SENTINEL** (*SENTINEL AI — Agentic Disaster Intelligence Platform*) is an integrated full-stack disaster assessment and emergency response decision-support system built for the **PromptWars × TechSpark** hackathon. It unifies satellite imagery analysis, drone (UAV) image and video processing, georeferencing, OpenStreetMap spatial lookups, and a multi-agent Google Gemini reasoning pipeline inside one responsive command-centre web application.

---

## 2. Problem Statement

During rapid-onset disasters such as urban floods, emergency response teams face fragmented, uncoordinated data streams:
- Satellite imagery shows macro-scale surface changes across wide regions but lacks street-level object visibility.
- Drone (UAV) photos and videos reveal stranded people, stalled vehicles, and damaged structures, yet raw footage often lacks structured geolocation or priority scoring.
- Public map layers show road networks without confirming whether flooded or blocked segments are actually passable.

Combining **satellite imagery**, **drone media**, and **geographic infrastructure context** into one explainable pipeline enables faster triage without sacrificing verification discipline.

---

## 3. Our Solution

**SENTINEL** transforms raw aerial media into structured, georeferenced, human-verified emergency response recommendations across an integrated workflow:

```
UPLOAD → ANALYSE → DETECT → GEOREFERENCE → ASSESS → PRIORITISE → RECOMMEND → VISUALISE → EXPORT
```

Design guardrails built into SENTINEL:
- **Never fabricates detections or GPS coordinates**: Missing coordinates are explicitly marked `not_georeferenced`; Gemini Vision observations without YOLO bounding boxes are labelled as unvalidated AI observations (`is_validated_detection: false`).
- **Clear separation of data origins**: Real uploaded analyses (`real_upload`) are strictly separated from simulated demonstration records (`simulated_demo`).
- **Decision support, not autonomous dispatch**: Every damage assessment and response plan flags uncertainties and marks `Requires field verification` / `Human Verification Required`.

---

## 4. Key Features

- **Satellite Image Analysis**: Accepts single satellite images, before/after pairs, and GeoTIFF files; computes OpenCV Gaussian-blurred pixel differencing and optical water-hue candidate overlays alongside Gemini Vision interpretation for buildings, infrastructure, flood candidates, and road conditions. *(Note: Optical RGB differencing/color heuristics are used rather than scientifically validated SAR flood segmentation.)*
- **Drone Image & Video Analysis**: Extracts timestamped frames from uploaded drone videos using OpenCV, generates annotated frame JPEGs and downloadable annotated MP4 videos, and supports YOLOv8 (`ultralytics` / OpenCV DNN `yolov8n.onnx` when model weights are provided) with a clearly labelled Gemini Vision fallback when local YOLO weights are absent.
- **Georeferencing & Positional Accuracy Engine**: Extracts EXIF GPS tags (Pillow), GeoTIFF CRS/bounds (Rasterio), and UAV camera parameters (`altitude_m`, `camera_heading_deg`, `camera_pitch_deg`, `focal_length_mm`, `sensor_width_mm`); supports manual coordinate assignment (`PATCH /detections/{id}/georef`) and computes mean positional error in metres when ground-truth reference coordinates are supplied (`POST /georef/evaluate-accuracy`).
- **Geospatial Intelligence (Chennai Default Map)**: Interactive Leaflet + OpenStreetMap map defaulting to **Chennai, Tamil Nadu, India** (`13.0827°N, 80.2707°E`, zoom `11`) without overriding actual detection coordinates; includes layer toggles, place/coordinate search, and nearby emergency facility queries (hospitals, fire stations, shelters) via OpenStreetMap Overpass with Nominatim bounded search fallback. Road accessibility is evaluated strictly from observed road-condition evidence, never assumed from OSM road lines alone.
- **SENTINEL AI Multi-Agent Coordination**: Executes five specialised agents plus a Main Coordinator (`POST /agents/analyse`) using deterministic spatial/evidence checks and consolidated Gemini structured JSON reasoning (`gemini-3.8-flash` with automatic transient-error model fallback).
- **Emergency Response Planner**: Groups and prioritises sectors (`high`, `medium`, `low`) and answers five explainability questions per location (*What was detected? Where? Why important? Recommended action? Additional info needed?*).
- **CSV & GeoJSON Exports + Demo Mode**: One-click CSV (`GET /reports/csv`) and valid GeoJSON `FeatureCollection` (`GET /reports/geojson`) downloads, plus a one-click labelled **Load Demo Scenario** (`POST /demo/load`).
- **Responsive Multi-Device UI**: Tested across desktop (`1920px`–`1366px`), tablet (`1024px`–`768px`), and mobile (`430px`–`360px`) with a slide-over mobile/tablet navigation drawer.

---

## 5. How It Works & Architecture

```mermaid
flowchart LR
    U["User Browser<br/>(React + TypeScript + Leaflet)"] -->|Upload Media & Metadata| API["FastAPI Backend<br/>(main.py)"]
    API --> META["Metadata Extractor<br/>(Pillow EXIF / Rasterio GeoTIFF / OpenCV)"]
    API --> CV["CV Pipeline (cv_service.py)<br/>OpenCV Diff / Video Frames / YOLO or Fallback"]
    CV -->|Uploaded Images & Frames| GEM["Google Gemini API<br/>(gemini-3.8-flash)"]
    CV --> GEO["Georeferencing Engine<br/>(GeoTIFF / Pinhole / Manual / Accuracy m)"]
    API --> OSM["Spatial Service<br/>(Shapely + OSM Overpass / Nominatim)"]
    GEO --> AGENTS["SENTINEL AI Multi-Agent Coordinator<br/>1. Detection & Interpretation<br/>2. Damage Assessment<br/>3. Spatial Intelligence<br/>4. Priority Assessment<br/>5. Emergency Response"]
    OSM --> AGENTS
    GEM --> AGENTS
    AGENTS --> DB[("SQLite Storage<br/>disaster_intel.db")]
    DB -->|JSON, CSV, GeoJSON, Annotated Media| U
```

---

## 6. Technology Stack

| Layer | Technologies Used |
|---|---|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS, Lucide React, Leaflet, OpenStreetMap |
| **Backend** | Python (3.12+ / 3.14 tested locally), FastAPI, Pydantic, Uvicorn, SQLite |
| **AI & Computer Vision** | Google Gemini API (`google-genai`), OpenCV (`opencv-python-headless`), Pillow, NumPy *(optional local `ultralytics` / ONNX `yolov8n.onnx`)* |
| **Geospatial** | GeoPandas, Shapely, Rasterio, Tifffile, OpenStreetMap (Overpass & Nominatim), GeoJSON |

---

## 7. Project Structure

```text
promptwars_project/
├── .gitignore
├── DEPLOYMENT.md
├── LINKEDIN_POST.md
├── README.md
├── render.yaml
├── backend/
│   ├── .env.example
│   ├── main.py                        # FastAPI routes, static media mounts, CORS, health & exports
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py                  # Env configuration, STORAGE_DIR, allowed types, size limits
│   │   ├── database.py                # SQLite schema initialization and CRUD queries
│   │   ├── demo_data.py               # Clearly labelled simulated flood scenario dataset
│   │   ├── schemas.py                 # Pydantic request/response schemas
│   │   └── services/
│   │       ├── agents_service.py      # 5 specialised agents + Main Coordinator
│   │       ├── cv_service.py          # Satellite differencing & drone frame/detection pipeline
│   │       ├── gemini_service.py      # Backend-only Gemini client with model fallback chain
│   │       ├── georef_service.py      # GeoTIFF/camera georeferencing & Haversine accuracy eval
│   │       ├── metadata_service.py    # EXIF, GeoTIFF, GeoJSON, and OpenCV video metadata
│   │       └── spatial_service.py     # OSM facility lookup & evidence-based road accessibility
│   └── tests/
│       └── test_api.py                # Automated FastAPI unittest suite
└── frontend/
    ├── .env.example
    ├── index.html                     # SENTINEL title, metadata, favicons, manifest
    ├── package.json
    ├── vercel.json
    ├── public/                        # SENTINEL logo, favicon.ico, PNG icons, site.webmanifest
    └── src/
        ├── App.tsx                    # Root state & 6-page view switcher
        ├── api/client.ts              # Typed API client & XHR upload progress handler
        ├── assets/sentinel-logo.jpg   # Official SENTINEL logo asset
        ├── components/
        │   ├── DisasterMap.tsx        # Leaflet map (Chennai default center + layer controls)
        │   ├── EmptyState.tsx
        │   ├── Layout.tsx             # Sidebar, mobile/tablet drawer, incident selector, exports
        │   └── StatusBadge.tsx        # Data origin & severity badges
        ├── pages/
        │   ├── OverviewDashboard.tsx
        │   ├── DataUploadCentre.tsx
        │   ├── AIAnalysisCentre.tsx
        │   ├── GeospatialIntelligence.tsx
        │   ├── AgenticCoordination.tsx
        │   └── EmergencyResponsePlanner.tsx
        └── types/index.ts
```

---

## 8. Installation and Local Setup

### Prerequisites
- Python `3.12+`
- Node.js `20+` and `npm`
- A Google Gemini API key

### 1. Clone the Repository
```bash
git clone https://github.com/nitesh926k/promptwars_project.git
cd promptwars_project
```

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Edit `backend/.env` and set your `GEMINI_API_KEY` (never commit `.env`).

Start the FastAPI server:
```powershell
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup
In a second terminal:
```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open `http://127.0.0.1:5173/` in your browser.

---

## 9. Environment Variables

### Backend (`backend/.env.example`)
```env
# Google Gemini API key (required for Gemini Vision & Multi-Agent reasoning)
GEMINI_API_KEY=your_gemini_api_key_here

# Optional Gemini model override (defaults to gemini-3.8-flash)
GEMINI_MODEL=gemini-3.8-flash

# Optional persistent disk mount path (e.g. /var/data on Render Persistent Disk)
STORAGE_DIR=

# Backend server & CORS settings
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAX_UPLOAD_SIZE_MB=100
```

### Frontend (`frontend/.env.example`)
```env
# FastAPI backend base URL (no trailing slash)
VITE_API_BASE_URL=http://127.0.0.1:8000
```

---

## 10. How to Use

1. **Explore Demo or Start Fresh**: Click **Load Demo Scenario** in the top header to populate the clearly labelled simulated flood scenario, or go straight to **Data Upload Centre** to upload real data.
2. **Upload Media**: Upload satellite images, before/after pairs, GeoTIFFs, drone images, or drone MP4 videos with optional GPS, altitude, and camera calibration metadata.
3. **Run SENTINEL AI Analysis**: Open **SENTINEL AI Analysis** to run either the **Satellite Pipeline** (change/water overlay + Gemini Vision damage interpretation) or the **Drone Pipeline** (OpenCV frame extraction, annotated frames/MP4, detection/observation fallback).
4. **Inspect Map & Georeferencing**: Open **Geospatial & Georef** to inspect the Chennai-default interactive map, query nearby OpenStreetMap facilities, assign manual coordinates to un-georeferenced detections, or evaluate ground-truth positional error in metres.
5. **Coordinate Agents & Export Reports**: Run **SENTINEL AI Agents** to execute the 5-agent + Coordinator pipeline, review prioritized cards in **Response Planner**, and download **CSV** or **GeoJSON** reports from the sidebar or planner header.

---

## 11. Deployment

Deployment blueprints are configured for **Render** (backend) and **Vercel** (frontend) — see [DEPLOYMENT.md](./DEPLOYMENT.md) for full steps:
- **Backend (Render)** via [`render.yaml`](./render.yaml): Root directory `backend`, build `pip install -r requirements.txt`, start `uvicorn main:app --host 0.0.0.0 --port $PORT`, health check `/health`, and secure `GEMINI_API_KEY` environment variable.
- **Frontend (Vercel)** via [`frontend/vercel.json`](./frontend/vercel.json): Root directory `frontend`, build `npm run build`, output `dist`, and `VITE_API_BASE_URL` pointing to the deployed Render URL.
- **Ephemeral Storage Note**: On Render's free tier, container disk is ephemeral across restarts/sleeps. Set `STORAGE_DIR` to a mounted Persistent Disk path on paid plans, or re-upload / reload the demo scenario on restart.

*(Live public Render/Vercel URLs will be added here once cloud hosting is published.)*

---

## 12. Testing

### Backend Automated Unit & API Tests
Runs `unittest` against FastAPI `TestClient` using an isolated temporary `STORAGE_DIR` (covering `/health`, demo lifecycle, accuracy evaluation, file validation, GeoTIFF parsing, pinhole projection, satellite & drone frame extraction, deterministic multi-agent coordination, CSV/GeoJSON exports, and invalid Gemini key handling):
```powershell
backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

### Frontend TypeScript Check & Production Build
```powershell
cd frontend
npx tsc -b --noEmit
npm run build
```

---

## 13. Limitations and Future Scope

- **Local YOLO Weights**: Lightweight YOLO (`ultralytics` / `yolov8n.onnx`) is not bundled by default to keep CPU-only setup lightweight; when weights are absent in `backend/models/`, the drone pipeline clearly falls back to unvalidated Gemini Vision observations without inventing bounding boxes.
- **Optical Flood Proxy**: Satellite change overlays rely on RGB pixel differencing and optical water-hue heuristics plus Gemini Vision rather than calibrated SAR flood segmentation.
- **Georeferencing Precision**: Camera pinhole projection accuracy depends on provided altitude/optics metadata, and 10-metre positional accuracy is only reported when ground-truth reference checkpoints are supplied.
- **Ephemeral Cloud Storage & Unverified Live Dispatch**: Uploaded files and SQLite records use local disk unless `STORAGE_DIR` points to persistent storage, and emergency facility records do not reflect real-time hospital bed or rescue inventory.
- **Future Scope**: Integrating bundled ONNX/YOLO aerial detection weights, SAR satellite ingestion, object storage (S3/R2) for media persistence, and live emergency resource feeds.

---

## 14. Team and Acknowledgements

Developed as a **PromptWars × TechSpark** hackathon project.
Built with FastAPI, React, Leaflet, OpenStreetMap, OpenCV, Rasterio, Shapely, GeoPandas, and the Google Gemini API.

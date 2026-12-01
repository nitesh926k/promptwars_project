# Deployment Guide — Vercel (Frontend) & Render (Backend)

## GitHub Repository
- Repository: `https://github.com/nitesh926k/promptwars_project`

---

## 1. Deploy Backend on Render (`backend/`)

This repo includes a root [`render.yaml`](./render.yaml) blueprint configured for Render Web Services:
- **Root Directory**: `backend`
- **Runtime**: Python (`3.12.8`)
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/health`

### Required Render Environment Variables
Set these in the Render Dashboard (never commit `.env` files):
- `GEMINI_API_KEY`: Your Google Gemini API key
- `GEMINI_MODEL`: `gemini-3.8-flash`
- `CORS_ORIGINS`: Comma-separated allowed frontend URLs, e.g. `https://your-vercel-app.vercel.app,http://localhost:5173`
  *(Note: `backend/main.py` also includes a regex `https://.*\.vercel\.app` to support Vercel preview deployments automatically.)*
- `MAX_UPLOAD_SIZE_MB`: `100`
- `STORAGE_DIR` *(optional)*: Leave unset on Render Free Tier, or set to your Render Persistent Disk mount path (e.g. `/var/data`) on paid plans.

### Storage & Ephemeral Filesystem Notice (Render Free Tier)
Render's default instance filesystem is **ephemeral** (it resets whenever the service restarts, sleeps, or redeploys).
- Uploaded imagery/videos, generated overlays/MP4s, and SQLite records (`data/disaster_intel.db`) persist only for the active container lifecycle unless a Render Persistent Disk is mounted and `STORAGE_DIR` is pointed to it.
- If an instance restarts, the backend automatically re-initializes the SQLite schema, returns HTTP `410` with a clear re-upload prompt if an older upload path is no longer on disk, and keeps one-click **Load Demo Scenario** available at all times.

### Verify Backend Deployment
Once Render finishes building, verify:
1. `GET https://<your-render-service>.onrender.com/health` returns `{"status": "ok", ...}`
2. `GET https://<your-render-service>.onrender.com/health/gemini` confirms Gemini reachability.

---

## 2. Deploy Frontend on Vercel (`frontend/`)

This repo includes [`frontend/vercel.json`](./frontend/vercel.json) for SPA routing and Vite builds:
- **Root Directory**: `frontend`
- **Framework Preset**: Vite
- **Build Command**: `npm run build`
- **Output Directory**: `dist`

### Required Vercel Environment Variables
- `VITE_API_BASE_URL`: Your live Render backend URL with no trailing slash, e.g. `https://<your-render-service>.onrender.com`

### Post-Deployment Verification Checklist
1. Open the live Vercel URL and confirm the **System Health** widget in the sidebar shows `ONLINE`.
2. Click **Load Demo Scenario** and confirm KPIs, Leaflet map markers/polygons, agent synthesis, and response plans populate.
3. Upload a sample satellite image and drone image/video in **Data Upload Centre** and run both pipelines in **AI Analysis Centre**.
4. Test **Export CSV** and **Export GeoJSON** downloads.

---

## Live URLs Record (Update after publishing to Render & Vercel)
- **GitHub Repository URL**: `https://github.com/nitesh926k/promptwars_project`
- **Live Frontend URL (Vercel)**: `[ADD_LIVE_VERCEL_URL_AFTER_DEPLOY]`
- **Live Backend URL (Render)**: `[ADD_LIVE_RENDER_URL_AFTER_DEPLOY]`

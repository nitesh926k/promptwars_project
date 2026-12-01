# LinkedIn Project Announcement Draft (Ready for Manual Review & Publishing)

> **Note:** Nothing has been published automatically. Review, insert your live Vercel/Render URLs after deploying, and publish manually on LinkedIn.

---

## LinkedIn Post Draft

🚀 Excited to share **SENTINEL** — our **Agentic AI-Powered Disaster Assessment & Emergency Response System** powered by **SENTINEL AI**! 🌍🛰️

When floods or severe disasters strike, emergency responders are flooded with fragmented satellite imagery, drone footage, and unverified reports—while struggling to pinpoint where stranded civilians are and which roads are actually passable.

To tackle this, I built an integrated end-to-end disaster intelligence command centre that turns raw aerial media into explainable, georeferenced response plans:

🔹 **Full Workflow**: `UPLOAD → ANALYSE → DETECT → GEOREFERENCE → ASSESS → PRIORITISE → RECOMMEND → VISUALISE → EXPORT`
🔹 **Satellite & Drone CV Pipelines**:
  • Before/after satellite image pixel differencing + optical inundation candidate overlays + Gemini Vision structural/road interpretation
  • OpenCV drone video frame extraction with bounding-box annotations, confidence scores, timestamps, and annotated MP4 generation (with a clearly labelled Gemini visual fallback when YOLO weights aren't present—never inventing bounding boxes)
🔹 **Georeferencing & Accuracy Engine**: Projects detections via GeoTIFF bounds or UAV camera/GNSS parameters, supports manual coordinate assignment when GPS is absent, and evaluates ground-truth mean positional error in metres
🔹 **6-Agent Gemini Architecture**:
  1. Detection Agent
  2. Damage Assessment Agent
  3. Spatial Intelligence Agent (OpenStreetMap Overpass facility lookup + evidence-based road accessibility)
  4. Priority Assessment Agent
  5. Emergency Response Agent
  6. Main Coordinator Agent (synthesizes findings & flags cross-agent inconsistencies)
🔹 **Interactive Tactical Map & Exports**: Dark command-centre UI built with React, TypeScript, Tailwind CSS, and Leaflet + OpenStreetMap, with one-click CSV and GeoJSON exports + a clearly labelled Simulated Demo Scenario.

🛠 **Tech Stack**: React • TypeScript • Vite • Tailwind CSS • Leaflet • Python • FastAPI • Pydantic • SQLite • OpenCV • Rasterio • Shapely • GeoPandas • Google Gemini API

🔗 **GitHub Repository**: https://github.com/nitesh926k/promptwars_project
🌐 **Live Application**: [INSERT_LIVE_VERCEL_URL]

Built with strict decision-support guardrails: separating verified data, model predictions, and simulated demo records while keeping human commanders in the loop. Feedback and thoughts are welcome!

#PromptWars #TechSpark #AgenticAI #DisasterResponse #GeospatialAI #ComputerVision #GoogleGemini #FastAPI #React #OpenStreetMap

---

## Project Demonstration Checklist
- [ ] Push latest commits to GitHub (`git push origin main`)
- [ ] Deploy `backend/` on Render with `GEMINI_API_KEY` and `CORS_ORIGINS`
- [ ] Deploy `frontend/` on Vercel with `VITE_API_BASE_URL` pointing to Render
- [ ] Verify `/health` and `/health/gemini` on live Render URL
- [ ] Test one-click **Load Demo Scenario** on live Vercel URL
- [ ] Test uploading a real drone image/video + satellite image and running both AI pipelines
- [ ] Verify interactive Leaflet map layers, facility query, and CSV/GeoJSON downloads
- [ ] Paste live Vercel URL into the LinkedIn post above and publish manually

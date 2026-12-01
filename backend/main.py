from __future__ import annotations

import csv
import io
import json
import mimetypes
import shutil
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.config import (
    ALL_ALLOWED_EXTENSIONS,
    ALLOWED_GEO_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    CORS_ORIGINS,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_SIZE_MB,
    MODELS_DIR,
    OUTPUT_DIR,
    STORAGE_DIR,
    UPLOAD_DIR,
    USING_CUSTOM_STORAGE_DIR,
)
from app.database import (
    clear_simulated_demo_data,
    get_detection,
    get_disaster,
    get_upload,
    init_db,
    insert_affected_zones,
    insert_agent_run,
    insert_damage_assessments,
    insert_detections,
    insert_disaster,
    insert_upload,
    list_affected_zones,
    list_agent_runs,
    list_damage_assessments,
    list_detections,
    list_disasters,
    list_facilities,
    list_response_plans,
    list_uploads,
    replace_response_plans_for_disaster,
    update_detection_location,
    upsert_facilities,
    utc_now_iso,
)
from app.demo_data import load_demo_scenario
from app.schemas import (
    AccuracyEvalRequest,
    AgentAnalysisRequest,
    CreateDisasterRequest,
    DroneAnalysisRequest,
    ManualGeorefRequest,
    SatelliteAnalysisRequest,
)
from app.services.agents_service import run_multi_agent_coordination
from app.services.cv_service import (
    ULTRALYTICS_AVAILABLE,
    run_drone_analysis,
    run_satellite_analysis,
)
from app.services.gemini_service import gemini_service
from app.services.georef_service import evaluate_georeferencing_accuracy
from app.services.metadata_service import (
    extract_geojson_metadata,
    extract_image_metadata,
    extract_video_metadata,
)
from app.services.spatial_service import fetch_osm_facilities_near, rank_nearby_facilities


init_db()

app = FastAPI(
    title="SENTINEL | Disaster Intelligence API",
    version="1.0.0",
    description="SENTINEL AI — Agentic AI-Powered Disaster Assessment & Emergency Response System",
)

# Allow configured CORS origins + Vercel preview/production deployments
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return structured JSON on unhandled exceptions so CORS middleware attaches headers."""
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error ({type(exc).__name__}): {exc}"},
    )


@app.get("/")
def root_info() -> dict[str, str]:
    return {
        "service": "SENTINEL | Disaster Intelligence API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
    }

app.mount("/outputs", StaticFiles(directory=str(OUTPUT_DIR)), name="outputs")
app.mount("/uploaded-files", StaticFiles(directory=str(UPLOAD_DIR)), name="uploaded-files")


@app.get("/health")
def health_check() -> dict[str, Any]:
    onnx_exists = (MODELS_DIR / "yolov8n.onnx").exists()
    yolo_mode = (
        "ultralytics"
        if ULTRALYTICS_AVAILABLE
        else ("onnx_dnn" if onnx_exists else "gemini_vision_fallback")
    )
    return {
        "status": "ok",
        "service": "disaster-intelligence-api",
        "timestamp": utc_now_iso(),
        "gemini_configured": gemini_service.is_configured,
        "gemini_model": gemini_service.model_name,
        "yolo_mode": yolo_mode,
        "max_upload_size_mb": MAX_UPLOAD_SIZE_MB,
        "storage_mode": "persistent_custom_dir" if USING_CUSTOM_STORAGE_DIR else "local_ephemeral",
        "storage_dir": str(STORAGE_DIR),
    }


@app.get("/health/gemini")
def health_gemini() -> dict[str, Any]:
    return gemini_service.test_connection()


@app.post("/demo/load")
def api_load_demo() -> dict[str, Any]:
    summary = load_demo_scenario()
    return {"status": "loaded", "data_origin": "simulated_demo", **summary}


@app.delete("/demo/clear")
def api_clear_demo() -> dict[str, str]:
    clear_simulated_demo_data()
    return {"status": "cleared"}


@app.get("/overview")
def api_overview(disaster_id: Optional[str] = None) -> dict[str, Any]:
    disasters = list_disasters()
    uploads = list_uploads(disaster_id)
    detections = list_detections(disaster_id=disaster_id)
    assessments = list_damage_assessments(disaster_id=disaster_id)
    zones = list_affected_zones(disaster_id=disaster_id)
    plans = list_response_plans(disaster_id=disaster_id)
    agent_runs = list_agent_runs(disaster_id=disaster_id)

    sat_uploads = [u for u in uploads if u["source_type"] == "satellite"]
    drone_videos = [u for u in uploads if u["media_category"] == "drone_video"]
    drone_images = [u for u in uploads if u["media_category"] == "drone_image"]
    high_priority = [p for p in plans if p["priority"] == "high"]

    real_counts = {
        "disasters": sum(1 for d in disasters if d.get("data_origin") == "real_upload"),
        "uploads": sum(1 for u in uploads if u.get("data_origin") == "real_upload"),
        "detections": sum(1 for d in detections if d.get("data_origin") == "real_upload"),
        "zones": sum(1 for z in zones if z.get("data_origin") == "real_upload"),
        "high_priority": sum(1 for p in high_priority if p.get("data_origin") == "real_upload"),
    }
    demo_counts = {
        "disasters": sum(1 for d in disasters if d.get("data_origin") == "simulated_demo"),
        "uploads": sum(1 for u in uploads if u.get("data_origin") == "simulated_demo"),
        "detections": sum(1 for d in detections if d.get("data_origin") == "simulated_demo"),
        "zones": sum(1 for z in zones if z.get("data_origin") == "simulated_demo"),
        "high_priority": sum(1 for p in high_priority if p.get("data_origin") == "simulated_demo"),
    }

    return {
        "totals": {
            "total_assessments": len(assessments),
            "satellite_images": len(sat_uploads),
            "drone_videos": len(drone_videos),
            "drone_images": len(drone_images),
            "detected_objects": len(detections),
            "georeferenced_objects": sum(
                1 for d in detections if d.get("latitude") is not None and d.get("longitude") is not None
            ),
            "affected_zones": len(zones),
            "high_priority_locations": len(high_priority),
        },
        "real_counts": real_counts,
        "demo_counts": demo_counts,
        "recent_assessments": assessments[:6],
        "recent_uploads": uploads[:6],
        "latest_recommendations": plans[:6],
        "latest_agent_run": agent_runs[0] if agent_runs else None,
    }


@app.get("/disasters")
def api_list_disasters() -> list[dict[str, Any]]:
    return list_disasters()


@app.post("/disasters")
def api_create_disaster(payload: CreateDisasterRequest) -> dict[str, Any]:
    record = {
        "id": f"dis-{uuid.uuid4().hex[:8]}",
        "name": payload.name,
        "disaster_type": payload.disaster_type,
        "region": payload.region,
        "status": "active",
        "center_lat": payload.center_lat,
        "center_lon": payload.center_lon,
        "data_origin": "real_upload",
        "created_at": utc_now_iso(),
        "notes": payload.notes,
    }
    return insert_disaster(record)


@app.get("/uploads")
def api_list_uploads(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    return list_uploads(disaster_id)


@app.post("/uploads")
async def api_upload_file(
    file: UploadFile = File(...),
    disaster_id: Optional[str] = Form(None),
    disaster_name: Optional[str] = Form(None),
    media_category: str = Form("drone_image"),
    disaster_type: str = Form("flood"),
    location_name: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    altitude_m: Optional[float] = Form(None),
    camera_heading_deg: Optional[float] = Form(None),
    camera_pitch_deg: Optional[float] = Form(None),
    focal_length_mm: Optional[float] = Form(None),
    sensor_width_mm: Optional[float] = Form(None),
    pair_group_id: Optional[str] = Form(None),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    safe_name = Path(file.filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALL_ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(ALL_ALLOWED_EXTENSIONS)}",
        )

    valid_categories = {
        "satellite_image",
        "satellite_before",
        "satellite_after",
        "satellite_geotiff",
        "drone_image",
        "drone_video",
    }
    if media_category not in valid_categories:
        raise HTTPException(status_code=400, detail=f"Invalid media_category '{media_category}'")

    # Validate disaster or auto-create one if user supplied a new disaster name
    if disaster_id:
        disaster = get_disaster(disaster_id)
        if not disaster:
            raise HTTPException(status_code=404, detail=f"Disaster '{disaster_id}' not found")
    else:
        d_id = f"dis-{uuid.uuid4().hex[:8]}"
        disaster = insert_disaster(
            {
                "id": d_id,
                "name": disaster_name or f"{disaster_type.title()} Event — {location_name or safe_name}",
                "disaster_type": disaster_type,
                "region": location_name or "Uploaded Sector",
                "status": "active",
                "center_lat": latitude,
                "center_lon": longitude,
                "data_origin": "real_upload",
                "created_at": utc_now_iso(),
                "notes": "Auto-created from Data Upload Centre",
            }
        )
        disaster_id = d_id

    upload_id = f"upl-{uuid.uuid4().hex[:8]}"
    stored_filename = f"{upload_id}_{safe_name}"
    dest_path = UPLOAD_DIR / stored_filename

    total_bytes = 0
    try:
        with dest_path.open("wb") as out_f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    out_f.close()
                    dest_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds {MAX_UPLOAD_SIZE_MB} MB size limit.",
                    )
                out_f.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to store file: {exc}")

    # Extract embedded metadata without rejecting images lacking GPS
    if ext in ALLOWED_VIDEO_EXTENSIONS:
        extracted = await run_in_threadpool(extract_video_metadata, dest_path)
    elif ext in {".geojson", ".json"}:
        extracted = await run_in_threadpool(extract_geojson_metadata, dest_path)
    else:
        extracted = await run_in_threadpool(extract_image_metadata, dest_path)

    final_lat = latitude if latitude is not None else extracted.get("latitude")
    final_lon = longitude if longitude is not None else extracted.get("longitude")
    final_alt = altitude_m if altitude_m is not None else extracted.get("altitude_m")
    final_focal = focal_length_mm if focal_length_mm is not None else extracted.get("focal_length_mm")

    has_geo = bool(
        extracted.get("has_geospatial_metadata")
        or (final_lat is not None and final_lon is not None)
    )
    geo_format = extracted.get("geospatial_format")
    if not geo_format and final_lat is not None and final_lon is not None:
        geo_format = "Manual_Coordinates"

    source_type = "satellite" if media_category.startswith("satellite") else "drone"
    mime_type = file.content_type or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"

    record = {
        "id": upload_id,
        "disaster_id": disaster_id,
        "filename": safe_name,
        "stored_path": str(dest_path),
        "media_category": media_category,
        "source_type": source_type,
        "mime_type": mime_type,
        "file_size_bytes": total_bytes,
        "disaster_type": disaster_type,
        "location_name": location_name,
        "has_geospatial_metadata": has_geo,
        "geospatial_format": geo_format,
        "latitude": final_lat,
        "longitude": final_lon,
        "altitude_m": final_alt,
        "camera_heading_deg": camera_heading_deg,
        "camera_pitch_deg": camera_pitch_deg,
        "focal_length_mm": final_focal,
        "sensor_width_mm": sensor_width_mm,
        "image_width": extracted.get("image_width"),
        "image_height": extracted.get("image_height"),
        "geo_bounds": extracted.get("geo_bounds"),
        "crs": extracted.get("crs"),
        "pair_group_id": pair_group_id,
        "data_origin": "real_upload",
        "uploaded_at": utc_now_iso(),
        "metadata_summary": {
            **(extracted.get("metadata_summary") or {}),
            "preview_url": f"/uploaded-files/{stored_filename}" if ext not in ALLOWED_GEO_EXTENSIONS or ext in {".tif", ".tiff"} else None,
        },
    }
    insert_upload(record)
    return {"upload": record, "disaster": disaster}


@app.post("/analysis/satellite")
async def api_analyse_satellite(payload: SatelliteAnalysisRequest) -> dict[str, Any]:
    disaster = get_disaster(payload.disaster_id)
    if not disaster:
        raise HTTPException(status_code=404, detail="Disaster not found")
    after_upload = get_upload(payload.upload_id)
    if not after_upload:
        raise HTTPException(status_code=404, detail="Target satellite upload not found")
    if after_upload.get("data_origin") == "simulated_demo":
        raise HTTPException(
            status_code=400,
            detail="Cannot run pixel CV pipeline on synthetic demo placeholder URI; upload an image or view loaded demo results.",
        )
    if not Path(after_upload["stored_path"]).exists():
        raise HTTPException(
            status_code=410,
            detail="Uploaded file is no longer present on disk (ephemeral storage reset). Please re-upload the image.",
        )

    before_upload = get_upload(payload.before_upload_id) if payload.before_upload_id else None
    if before_upload and not Path(before_upload["stored_path"]).exists():
        raise HTTPException(
            status_code=410,
            detail="Before-event file is no longer present on disk (ephemeral storage reset). Please re-upload it.",
        )

    try:
        result = await run_in_threadpool(
            run_satellite_analysis,
            disaster,
            after_upload,
            before_upload,
            payload.run_gemini_interpretation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    insert_damage_assessments(result["damage_assessments"])
    insert_affected_zones(result["affected_zones"])
    return result


@app.post("/analysis/drone")
async def api_analyse_drone(payload: DroneAnalysisRequest) -> dict[str, Any]:
    disaster = get_disaster(payload.disaster_id)
    if not disaster:
        raise HTTPException(status_code=404, detail="Disaster not found")
    upload = get_upload(payload.upload_id)
    if not upload:
        raise HTTPException(status_code=404, detail="Drone upload not found")
    if upload.get("data_origin") == "simulated_demo":
        raise HTTPException(
            status_code=400,
            detail="Cannot run CV extraction on synthetic demo placeholder URI; upload a real image/video or inspect loaded demo results.",
        )
    if not Path(upload["stored_path"]).exists():
        raise HTTPException(
            status_code=410,
            detail="Uploaded drone media is no longer present on disk (ephemeral storage reset). Please re-upload the file.",
        )

    try:
        result = await run_in_threadpool(
            run_drone_analysis,
            disaster,
            upload,
            payload.frame_interval_sec,
            payload.max_frames,
            payload.confidence_threshold,
            payload.use_gemini_fallback_if_needed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    insert_detections(result["detections"])
    insert_damage_assessments(result["damage_assessments"])
    return result


@app.get("/detections")
def api_list_detections(
    disaster_id: Optional[str] = None,
    upload_id: Optional[str] = None,
    georeferenced_only: bool = False,
) -> list[dict[str, Any]]:
    return list_detections(
        disaster_id=disaster_id,
        upload_id=upload_id,
        georeferenced_only=georeferenced_only,
    )


@app.patch("/detections/{detection_id}/georef")
def api_manual_georef(detection_id: str, payload: ManualGeorefRequest) -> dict[str, Any]:
    existing = get_detection(detection_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Detection not found")
    updated = update_detection_location(
        detection_id=detection_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        georef_method="manual_operator_input",
        accuracy_status="manual_input_unvalidated",
        notes=payload.notes,
    )
    return updated  # type: ignore[return-value]


@app.post("/georef/evaluate-accuracy")
def api_evaluate_accuracy(payload: AccuracyEvalRequest) -> dict[str, Any]:
    all_dets = {d["id"]: d for d in list_detections()}
    pairs = [p.model_dump() for p in payload.pairs]
    return evaluate_georeferencing_accuracy(all_dets, pairs)


@app.get("/damage-assessments")
def api_damage_assessments(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    return list_damage_assessments(disaster_id=disaster_id)


@app.get("/affected-zones")
def api_affected_zones(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    return list_affected_zones(disaster_id=disaster_id)


@app.get("/locations")
def api_locations(disaster_id: Optional[str] = None) -> dict[str, Any]:
    detections = list_detections(disaster_id=disaster_id, georeferenced_only=True)
    zones = list_affected_zones(disaster_id=disaster_id)
    assessments = [
        a
        for a in list_damage_assessments(disaster_id=disaster_id)
        if a.get("latitude") is not None and a.get("longitude") is not None
    ]
    disasters = list_disasters()
    return {
        "disasters": disasters,
        "detections": detections,
        "affected_zones": zones,
        "damage_points": assessments,
    }


@app.get("/facilities")
async def api_facilities(
    disaster_id: Optional[str] = None,
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lon: Optional[float] = Query(None, ge=-180, le=180),
    radius_m: int = Query(5000, ge=500, le=25000),
    query_osm: bool = False,
) -> dict[str, Any]:
    stored = list_facilities(disaster_id=disaster_id)
    osm_status = "stored_only"
    osm_items: list[dict[str, Any]] = []

    if query_osm and lat is not None and lon is not None:
        osm_items, osm_status = await run_in_threadpool(
            fetch_osm_facilities_near, lat, lon, radius_m
        )
        if osm_items:
            for item in osm_items:
                item["disaster_id"] = disaster_id
            upsert_facilities(osm_items)
            stored = list_facilities(disaster_id=disaster_id)

    if lat is not None and lon is not None:
        ranked = rank_nearby_facilities(lat, lon, stored, max_results=20)
        return {"facilities": ranked, "osm_status": osm_status}

    return {"facilities": stored, "osm_status": osm_status}


@app.post("/agents/analyse")
async def api_agents_analyse(payload: AgentAnalysisRequest) -> dict[str, Any]:
    disaster = get_disaster(payload.disaster_id)
    if not disaster:
        raise HTTPException(status_code=404, detail="Disaster not found")

    agent_run, plans = await run_in_threadpool(
        run_multi_agent_coordination, disaster, payload.include_gemini_reasoning
    )
    insert_agent_run(agent_run)
    replace_response_plans_for_disaster(
        disaster["id"], plans, origin=disaster.get("data_origin", "real_upload")
    )
    return {"agent_run": agent_run, "response_plans": plans}


@app.get("/agents/runs")
def api_list_agent_runs(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    return list_agent_runs(disaster_id=disaster_id)


@app.get("/response-plans")
def api_response_plans(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    return list_response_plans(disaster_id=disaster_id)


@app.get("/reports/csv")
def api_export_csv(disaster_id: Optional[str] = None) -> StreamingResponse:
    detections = list_detections(disaster_id=disaster_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "object_id",
            "disaster_id",
            "object_class",
            "confidence",
            "bounding_box",
            "latitude",
            "longitude",
            "timestamp",
            "source",
            "georeferencing_method",
            "location_accuracy_status",
            "detection_method",
            "is_validated_detection",
            "damage_status",
            "data_origin",
        ]
    )
    for d in detections:
        writer.writerow(
            [
                d["id"],
                d["disaster_id"],
                d["object_class"],
                d.get("confidence") if d.get("confidence") is not None else "",
                json.dumps(d.get("bbox")) if d.get("bbox") is not None else "",
                d.get("latitude") if d.get("latitude") is not None else "",
                d.get("longitude") if d.get("longitude") is not None else "",
                d["timestamp"],
                d["source"],
                d.get("georeferencing_method", ""),
                d.get("location_accuracy_status", ""),
                d.get("detection_method", ""),
                d.get("is_validated_detection", True),
                d.get("damage_status", ""),
                d.get("data_origin", "real_upload"),
            ]
        )
    output.seek(0)
    filename = f"disaster_detections_{disaster_id or 'all'}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/reports/geojson")
def api_export_geojson(disaster_id: Optional[str] = None) -> JSONResponse:
    detections = list_detections(disaster_id=disaster_id, georeferenced_only=True)
    zones = list_affected_zones(disaster_id=disaster_id)

    features: list[dict[str, Any]] = []
    for d in detections:
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(d["longitude"]), float(d["latitude"])],
                },
                "properties": {
                    "feature_category": "detection",
                    "object_id": d["id"],
                    "disaster_id": d["disaster_id"],
                    "object_class": d["object_class"],
                    "confidence": d.get("confidence"),
                    "bbox": d.get("bbox"),
                    "timestamp": d["timestamp"],
                    "source": d["source"],
                    "damage_status": d.get("damage_status"),
                    "georeferencing_method": d.get("georeferencing_method"),
                    "location_accuracy_status": d.get("location_accuracy_status"),
                    "detection_method": d.get("detection_method"),
                    "is_validated_detection": d.get("is_validated_detection"),
                    "data_origin": d.get("data_origin", "real_upload"),
                },
            }
        )

    for z in zones:
        features.append(
            {
                "type": "Feature",
                "geometry": z["geometry"],
                "properties": {
                    "feature_category": "affected_zone",
                    "zone_id": z["id"],
                    "disaster_id": z["disaster_id"],
                    "name": z["name"],
                    "zone_type": z["zone_type"],
                    "severity": z["severity"],
                    "confidence_level": z["confidence_level"],
                    "area_sq_km": z.get("area_sq_km"),
                    "description": z.get("description"),
                    "requires_field_verification": z.get("requires_field_verification", True),
                    "data_origin": z.get("data_origin", "real_upload"),
                },
            }
        )

    geojson = {
        "type": "FeatureCollection",
        "metadata": {
            "generated_at": utc_now_iso(),
            "disaster_id_filter": disaster_id,
            "feature_count": len(features),
        },
        "features": features,
    }
    filename = f"disaster_intelligence_{disaster_id or 'all'}.geojson"
    return JSONResponse(
        content=geojson,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

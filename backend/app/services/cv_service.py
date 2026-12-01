from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
from PIL import Image

from app.config import MODELS_DIR, OUTPUT_DIR
from app.database import utc_now_iso
from app.services.gemini_service import gemini_service
from app.services.georef_service import georeference_detection

try:
    import rasterio
    RASTERIO_AVAILABLE = True
except Exception:
    RASTERIO_AVAILABLE = False

try:
    from ultralytics import YOLO  # type: ignore
    ULTRALYTICS_AVAILABLE = True
except Exception:
    ULTRALYTICS_AVAILABLE = False


TARGET_COCO_CLASSES = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
    8: "boat",
}

CLASS_COLORS_BGR = {
    "person": (56, 189, 248),     # cyan-amber highlight
    "car": (245, 158, 11),        # amber
    "truck": (249, 115, 22),      # orange
    "bus": (239, 68, 68),         # red
    "boat": (34, 211, 238),       # cyan
    "motorcycle": (168, 85, 247), # purple
    "bicycle": (52, 211, 153),    # emerald
}

_YOLO_MODEL = None
_ONNX_NET = None


def _load_rgb_image_bgr(file_path: Path) -> Optional[np.ndarray]:
    ext = file_path.suffix.lower()
    if ext in {".tif", ".tiff", ".geotiff"} and RASTERIO_AVAILABLE:
        try:
            with rasterio.open(file_path) as src:
                count = min(3, src.count)
                arr = src.read(list(range(1, count + 1)))
                if arr.shape[0] == 1:
                    arr = np.repeat(arr, 3, axis=0)
                arr = np.transpose(arr, (1, 2, 0)).astype(np.float32)
                p2, p98 = np.percentile(arr, (2, 98))
                if p98 > p2:
                    arr = np.clip((arr - p2) / (p98 - p2) * 255.0, 0, 255)
                else:
                    arr = np.clip(arr, 0, 255)
                rgb = arr.astype(np.uint8)
                return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        except Exception:
            pass

    img = cv2.imread(str(file_path), cv2.IMREAD_COLOR)
    if img is not None:
        return img
    try:
        pil_img = Image.open(file_path).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def _get_yolo_detector() -> tuple[str, Any]:
    """
    Returns ('ultralytics', model) or ('onnx_dnn', net) or ('unavailable', None).
    """
    global _YOLO_MODEL, _ONNX_NET
    if ULTRALYTICS_AVAILABLE:
        if _YOLO_MODEL is None:
            weights = MODELS_DIR / "yolov8n.pt"
            _YOLO_MODEL = YOLO(str(weights) if weights.exists() else "yolov8n.pt")
        return "ultralytics", _YOLO_MODEL

    onnx_path = MODELS_DIR / "yolov8n.onnx"
    if onnx_path.exists():
        if _ONNX_NET is None:
            _ONNX_NET = cv2.dnn.readNetFromONNX(str(onnx_path))
        return "onnx_dnn", _ONNX_NET

    return "unavailable", None


def _detect_with_onnx_yolov8(
    net: Any, frame_bgr: np.ndarray, conf_thresh: float
) -> list[dict[str, Any]]:
    h, w = frame_bgr.shape[:2]
    size = 640
    scale = min(size / w, size / h)
    nw, nh = int(w * scale), int(h * scale)
    resized = cv2.resize(frame_bgr, (nw, nh))
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    pad_x = (size - nw) // 2
    pad_y = (size - nh) // 2
    canvas[pad_y : pad_y + nh, pad_x : pad_x + nw] = resized

    blob = cv2.dnn.blobFromImage(canvas, 1.0 / 255.0, (size, size), swapRB=True, crop=False)
    net.setInput(blob)
    preds = net.forward()
    # YOLOv8 ONNX output shape: (1, 84, 8400) -> transpose to (8400, 84)
    if preds.ndim == 3:
        preds = np.squeeze(preds, axis=0)
    if preds.shape[0] < preds.shape[1]:
        preds = preds.T

    boxes: list[list[int]] = []
    scores: list[float] = []
    class_ids: list[int] = []

    class_scores = preds[:, 4:]
    max_cls_ids = np.argmax(class_scores, axis=1)
    max_scores = class_scores[np.arange(len(preds)), max_cls_ids]

    mask = max_scores >= conf_thresh
    for row, cid, sc in zip(preds[mask], max_cls_ids[mask], max_scores[mask]):
        cid_int = int(cid)
        if cid_int not in TARGET_COCO_CLASSES:
            continue
        cx, cy, bw, bh = row[:4]
        x1 = int(((cx - bw / 2.0) - pad_x) / scale)
        y1 = int(((cy - bh / 2.0) - pad_y) / scale)
        x2 = int(((cx + bw / 2.0) - pad_x) / scale)
        y2 = int(((cy + bh / 2.0) - pad_y) / scale)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w - 1, x2), min(h - 1, y2)
        if x2 <= x1 or y2 <= y1:
            continue
        boxes.append([x1, y1, x2 - x1, y2 - y1])
        scores.append(float(sc))
        class_ids.append(cid_int)

    if not boxes:
        return []
    indices = cv2.dnn.NMSBoxes(boxes, scores, conf_thresh, 0.45)
    detections: list[dict[str, Any]] = []
    for idx in np.array(indices).flatten():
        bx, by, bw, bh = boxes[idx]
        detections.append(
            {
                "object_class": TARGET_COCO_CLASSES[class_ids[idx]],
                "confidence": round(scores[idx], 3),
                "bbox": [float(bx), float(by), float(bx + bw), float(by + bh)],
            }
        )
    return detections


def _detect_with_ultralytics(
    model: Any, frame_bgr: np.ndarray, conf_thresh: float
) -> list[dict[str, Any]]:
    results = model.predict(source=frame_bgr, conf=conf_thresh, verbose=False, device="cpu")
    detections: list[dict[str, Any]] = []
    for res in results:
        for box in res.boxes:
            cls_id = int(box.cls[0])
            if cls_id not in TARGET_COCO_CLASSES:
                continue
            conf = float(box.conf[0])
            x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0].tolist()]
            detections.append(
                {
                    "object_class": TARGET_COCO_CLASSES[cls_id],
                    "confidence": round(conf, 3),
                    "bbox": [x1, y1, x2, y2],
                }
            )
    return detections


def run_satellite_analysis(
    disaster: dict[str, Any],
    after_upload: dict[str, Any],
    before_upload: Optional[dict[str, Any]] = None,
    run_gemini: bool = True,
) -> dict[str, Any]:
    run_id = uuid.uuid4().hex[:10]
    now = utc_now_iso()
    after_path = Path(after_upload["stored_path"])
    after_bgr = _load_rgb_image_bgr(after_path)
    if after_bgr is None:
        raise ValueError(f"Could not read satellite image: {after_upload['filename']}")

    h, w = after_bgr.shape[:2]
    # Resize large images for fast CPU processing & preview generation
    max_dim = 1280
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        after_bgr = cv2.resize(after_bgr, (int(w * scale), int(h * scale)))
        h, w = after_bgr.shape[:2]

    hsv_after = cv2.cvtColor(after_bgr, cv2.COLOR_BGR2HSV)
    # Heuristic optical water / muddy floodwater mask (cyan-blue OR brownish-turbid low-saturation)
    blue_water = cv2.inRange(hsv_after, np.array([85, 35, 35]), np.array([135, 255, 220]))
    muddy_water = cv2.inRange(hsv_after, np.array([10, 25, 45]), np.array([32, 165, 190]))
    water_candidate = cv2.bitwise_or(blue_water, muddy_water)

    overlay = after_bgr.copy()
    before_bgr = None
    changed_pct = 0.0
    comparison_mode = "single_image_optical_heuristic"

    if before_upload is not None:
        before_path = Path(before_upload["stored_path"])
        before_bgr = _load_rgb_image_bgr(before_path)
        if before_bgr is not None:
            comparison_mode = "before_after_pixel_differencing"
            before_resized = cv2.resize(before_bgr, (w, h))
            blur_a = cv2.GaussianBlur(after_bgr, (7, 7), 0)
            blur_b = cv2.GaussianBlur(before_resized, (7, 7), 0)
            diff = cv2.absdiff(blur_a, blur_b)
            diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
            _, change_mask = cv2.threshold(diff_gray, 28, 255, cv2.THRESH_BINARY)
            kernel = np.ones((5, 5), np.uint8)
            change_mask = cv2.morphologyEx(change_mask, cv2.MORPH_OPEN, kernel)
            change_mask = cv2.morphologyEx(change_mask, cv2.MORPH_CLOSE, kernel)

            flood_change_mask = cv2.bitwise_and(change_mask, water_candidate)
            changed_pct = round(float(np.count_nonzero(change_mask)) / float(h * w) * 100.0, 2)
            flood_pct = round(
                float(np.count_nonzero(flood_change_mask)) / float(h * w) * 100.0, 2
            )

            # Tint general change in amber, water-like change in cyan
            overlay[change_mask > 0] = (
                overlay[change_mask > 0] * 0.55 + np.array([11, 158, 245]) * 0.45
            ).astype(np.uint8)
            overlay[flood_change_mask > 0] = (
                overlay[flood_change_mask > 0] * 0.45 + np.array([238, 211, 34]) * 0.55
            ).astype(np.uint8)
        else:
            flood_pct = round(float(np.count_nonzero(water_candidate)) / float(h * w) * 100.0, 2)
    else:
        flood_pct = round(float(np.count_nonzero(water_candidate)) / float(h * w) * 100.0, 2)
        overlay[water_candidate > 0] = (
            overlay[water_candidate > 0] * 0.55 + np.array([238, 211, 34]) * 0.45
        ).astype(np.uint8)

    overlay_filename = f"sat_analysis_{run_id}.png"
    overlay_path = OUTPUT_DIR / overlay_filename
    cv2.imwrite(str(overlay_path), overlay)
    overlay_url = f"/outputs/{overlay_filename}"

    # Gemini visual interpretation (optional)
    gemini_data = None
    gemini_error = None
    if run_gemini:
        imgs = [after_path]
        if before_upload is not None:
            imgs.insert(0, Path(before_upload["stored_path"]))
        prompt = (
            f"You are analyzing satellite disaster imagery for '{disaster['name']}' "
            f"(disaster_type={disaster['disaster_type']}, region={disaster['region']}). "
            f"Automated OpenCV image analysis measured: mode={comparison_mode}, "
            f"changed_pixels_pct={changed_pct}%, water_hue_candidate_pct={flood_pct}%. "
            "Do NOT claim scientifically validated SAR flood segmentation. "
            "Assess only what is visually observable and mark uncertain items as requiring field verification. "
            "Respond strictly in JSON with keys: building_damage, infrastructure_damage, flood_extent, road_conditions. "
            "Each value must be an object with: summary (string), severity (one of critical, severe, moderate, minor, unknown), "
            "confidence_level (one of high, medium, low, uncertain), requires_field_verification (boolean), uncertainty_note (string)."
        )
        gemini_data, gemini_error = gemini_service.generate_json(prompt, images=imgs)

    lat = after_upload.get("latitude") or disaster.get("center_lat")
    lon = after_upload.get("longitude") or disaster.get("center_lon")

    assessments: list[dict[str, Any]] = []
    categories = [
        ("flood_extent", "Flood-affected area candidate"),
        ("building_damage", "Possible building damage"),
        ("infrastructure_damage", "Possible infrastructure damage"),
        ("road_conditions", "Road network condition"),
    ]

    for cat_key, cat_label in categories:
        g_item = (gemini_data or {}).get(cat_key) if isinstance(gemini_data, dict) else None
        if isinstance(g_item, dict):
            summary = str(g_item.get("summary") or f"{cat_label} visual review completed.")
            severity = str(g_item.get("severity") or "unknown").lower()
            if severity not in {"critical", "severe", "moderate", "minor", "unknown"}:
                severity = "unknown"
            conf = str(g_item.get("confidence_level") or "low").lower()
            if conf not in {"high", "medium", "low", "uncertain"}:
                conf = "uncertain"
            req_verify = bool(g_item.get("requires_field_verification", True))
            unc_note = str(
                g_item.get("uncertainty_note")
                or "Visual interpretation from optical satellite imagery; requires field verification."
            )
            ev_type = (
                "pixel_differencing_and_gemini_vision"
                if before_upload
                else "optical_heuristic_and_gemini_vision"
            )
        else:
            if cat_key == "flood_extent":
                summary = (
                    f"{comparison_mode.replace('_', ' ').title()}: {changed_pct}% pixel change, "
                    f"{flood_pct}% optical water-hue candidate coverage (not scientifically validated flood segmentation)."
                )
                severity = "severe" if flood_pct >= 25 else ("moderate" if flood_pct >= 10 else "minor")
                conf = "low"
                req_verify = True
                unc_note = (
                    "Optical RGB differencing/color heuristic only; shadows, clouds, or roofs can cause false positives. Requires field verification."
                )
            else:
                summary = f"{cat_label}: Requires field verification — insufficient optical evidence without ground/high-res UAV confirmation."
                severity = "unknown"
                conf = "uncertain"
                req_verify = True
                unc_note = (
                    f"Requires field verification. ({gemini_error or 'Visual confirmation not available from satellite pixel diff alone.'})"
                )
            ev_type = comparison_mode

        assessments.append(
            {
                "id": f"dmg-{uuid.uuid4().hex[:8]}",
                "disaster_id": disaster["id"],
                "upload_id": after_upload["id"],
                "source": "satellite",
                "category": "road_condition" if cat_key == "road_conditions" else cat_key,
                "assessment_summary": summary,
                "severity": severity,
                "confidence_level": conf,
                "uncertainty_note": unc_note,
                "requires_field_verification": req_verify,
                "evidence_type": ev_type,
                "affected_area_pct": flood_pct if cat_key == "flood_extent" else (changed_pct if before_upload else None),
                "latitude": lat,
                "longitude": lon,
                "visual_overlay_url": overlay_url,
                "data_origin": after_upload.get("data_origin", "real_upload"),
                "created_at": now,
            }
        )

    # Create GeoJSON affected zone if upload has geospatial bounds or coordinates
    zones: list[dict[str, Any]] = []
    geo_bounds = after_upload.get("geo_bounds")
    poly_coords = None
    if geo_bounds and all(k in geo_bounds for k in ("west", "south", "east", "north")):
        w_lon, s_lat = float(geo_bounds["west"]), float(geo_bounds["south"])
        e_lon, n_lat = float(geo_bounds["east"]), float(geo_bounds["north"])
        poly_coords = [[[w_lon, s_lat], [e_lon, s_lat], [e_lon, n_lat], [w_lon, n_lat], [w_lon, s_lat]]]
    elif lat is not None and lon is not None:
        # ~600m representative analysis footprint around provided scene coordinate
        dlat, dlon = 0.003, 0.0035
        poly_coords = [
            [
                [lon - dlon, lat - dlat],
                [lon + dlon, lat - dlat],
                [lon + dlon, lat + dlat],
                [lon - dlon, lat + dlat],
                [lon - dlon, lat - dlat],
            ]
        ]

    if poly_coords is not None:
        zones.append(
            {
                "id": f"zone-{uuid.uuid4().hex[:8]}",
                "disaster_id": disaster["id"],
                "name": f"Satellite Footprint: {after_upload.get('location_name') or after_upload['filename']}",
                "zone_type": "flood_extent",
                "severity": assessments[0]["severity"],
                "confidence_level": assessments[0]["confidence_level"],
                "geometry": {"type": "Polygon", "coordinates": poly_coords},
                "area_sq_km": None,
                "description": assessments[0]["assessment_summary"],
                "requires_field_verification": True,
                "data_origin": after_upload.get("data_origin", "real_upload"),
                "created_at": now,
            }
        )

    return {
        "run_id": run_id,
        "comparison_mode": comparison_mode,
        "changed_area_pct": changed_pct,
        "water_candidate_pct": flood_pct,
        "visual_overlay_url": overlay_url,
        "used_gemini": gemini_data is not None,
        "gemini_error": gemini_error,
        "damage_assessments": assessments,
        "affected_zones": zones,
    }


def run_drone_analysis(
    disaster: dict[str, Any],
    upload: dict[str, Any],
    frame_interval_sec: float = 1.5,
    max_frames: int = 12,
    confidence_threshold: float = 0.25,
    use_gemini_fallback: bool = True,
) -> dict[str, Any]:
    run_id = uuid.uuid4().hex[:10]
    now = utc_now_iso()
    file_path = Path(upload["stored_path"])
    is_video = upload["media_category"] == "drone_video"

    frames_to_process: list[tuple[int, float, np.ndarray]] = []
    fps_out = 2.0

    if is_video:
        cap = cv2.VideoCapture(str(file_path))
        if not cap.isOpened():
            raise ValueError(f"OpenCV could not open drone video: {upload['filename']}")
        try:
            fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
            step = max(1, int(round(fps * frame_interval_sec)))
            idx = 0
            while len(frames_to_process) < max_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                if idx % step == 0:
                    ts_sec = round(idx / fps, 2)
                    frames_to_process.append((idx, ts_sec, frame))
                idx += 1
        finally:
            cap.release()
    else:
        img = _load_rgb_image_bgr(file_path)
        if img is None:
            raise ValueError(f"OpenCV could not read drone image: {upload['filename']}")
        frames_to_process.append((0, 0.0, img))

    if not frames_to_process:
        raise ValueError("No frames could be extracted from the uploaded drone media.")

    detector_mode, detector = _get_yolo_detector()
    detections_out: list[dict[str, Any]] = []
    annotated_frames: list[dict[str, Any]] = []
    video_writer = None
    annotated_video_url = None
    gemini_fallback_notes: list[str] = []
    used_gemini_fallback = False

    first_h, first_w = frames_to_process[0][2].shape[:2]
    if is_video and len(frames_to_process) > 0:
        vid_filename = f"drone_annotated_{run_id}.mp4"
        vid_path = OUTPUT_DIR / vid_filename
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        video_writer = cv2.VideoWriter(str(vid_path), fourcc, fps_out, (first_w, first_h))
        if video_writer.isOpened():
            annotated_video_url = f"/outputs/{vid_filename}"
        else:
            video_writer = None

    for f_idx, ts_sec, frame_bgr in frames_to_process:
        fh, fw = frame_bgr.shape[:2]
        annotated = frame_bgr.copy()
        frame_dets: list[dict[str, Any]] = []

        if detector_mode == "ultralytics":
            frame_dets = _detect_with_ultralytics(detector, frame_bgr, confidence_threshold)
            method_label = "yolov8n_ultralytics"
            is_validated = True
        elif detector_mode == "onnx_dnn":
            frame_dets = _detect_with_onnx_yolov8(detector, frame_bgr, confidence_threshold)
            method_label = "yolov8n_onnx_opencv_dnn"
            is_validated = True
        else:
            method_label = "yolo_unavailable"
            is_validated = False

        for det in frame_dets:
            x1, y1, x2, y2 = det["bbox"]
            cls_name = det["object_class"]
            conf = det["confidence"]
            color = CLASS_COLORS_BGR.get(cls_name, (56, 189, 248))
            cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
            label = f"{cls_name} {conf:.2f}"
            cv2.putText(
                annotated,
                label,
                (int(x1), max(18, int(y1) - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2,
                cv2.LINE_AA,
            )

            lat, lon, georef_method, acc_status = georeference_detection(
                upload, det["bbox"], fw, fh
            )
            detections_out.append(
                {
                    "id": f"det-{uuid.uuid4().hex[:8]}",
                    "disaster_id": disaster["id"],
                    "upload_id": upload["id"],
                    "source": "drone",
                    "object_class": cls_name,
                    "confidence": conf,
                    "bbox": det["bbox"],
                    "frame_index": f_idx,
                    "video_timestamp_sec": ts_sec,
                    "latitude": lat,
                    "longitude": lon,
                    "timestamp": now,
                    "damage_status": "requires_context_review",
                    "georeferencing_method": georef_method,
                    "location_accuracy_status": acc_status,
                    "detection_method": method_label,
                    "is_validated_detection": is_validated,
                    "annotated_media_url": None,  # populated below
                    "notes": f"Frame {f_idx} @ {ts_sec}s",
                    "data_origin": upload.get("data_origin", "real_upload"),
                }
            )

        # Timestamp & detector watermark
        watermark = f"t={ts_sec:.2f}s | frame={f_idx} | {method_label} | dets={len(frame_dets)}"
        cv2.rectangle(annotated, (8, 8), (min(fw - 8, 560), 36), (15, 23, 42), -1)
        cv2.putText(
            annotated,
            watermark,
            (14, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (226, 232, 240),
            1,
            cv2.LINE_AA,
        )

        frame_file = f"drone_frame_{run_id}_{f_idx}.jpg"
        frame_out_path = OUTPUT_DIR / frame_file
        cv2.imwrite(str(frame_out_path), annotated)
        frame_url = f"/outputs/{frame_file}"
        annotated_frames.append(
            {
                "frame_index": f_idx,
                "timestamp_sec": ts_sec,
                "image_url": frame_url,
                "detection_count": len(frame_dets),
            }
        )

        # Link detections from this frame to its annotated image URL
        for d in detections_out:
            if d["frame_index"] == f_idx and d["annotated_media_url"] is None:
                d["annotated_media_url"] = frame_url

        if video_writer is not None:
            resized_for_vid = cv2.resize(annotated, (first_w, first_h))
            video_writer.write(resized_for_vid)

    if video_writer is not None:
        video_writer.release()

    # Fallback: If YOLO could not be executed, run clearly labelled Gemini image interpretation
    # WITHOUT inventing bounding boxes.
    damage_assessments: list[dict[str, Any]] = []
    sample_frame_paths = [
        OUTPUT_DIR / f"drone_frame_{run_id}_{af['frame_index']}.jpg"
        for af in annotated_frames[:2]
    ]

    if detector_mode == "unavailable" and use_gemini_fallback:
        prompt = (
            f"Analyze these drone frames for disaster '{disaster['name']}' ({disaster['disaster_type']}). "
            "YOLO object detection is unavailable. Describe ONLY what objects (people, cars, trucks, buses, boats) "
            "and damage indicators are visually observable. Do NOT invent pixel bounding boxes. "
            "Respond strictly in JSON with keys: observed_objects (array of {object_class, approx_count, condition_note}), "
            "damage_summary (string), road_condition (string), severity (critical|severe|moderate|minor|unknown), "
            "confidence_level (high|medium|low|uncertain)."
        )
        g_res, g_err = gemini_service.generate_json(prompt, images=sample_frame_paths)
        if g_res is not None:
            used_gemini_fallback = True
            for obj in g_res.get("observed_objects", []):
                cls_name = str(obj.get("object_class", "unknown")).lower()
                count = int(obj.get("approx_count") or 1)
                note = str(obj.get("condition_note") or "Gemini visual observation (no validated bounding box)")
                lat, lon, georef_method, acc_status = georeference_detection(
                    upload, None, first_w, first_h
                )
                detections_out.append(
                    {
                        "id": f"det-{uuid.uuid4().hex[:8]}",
                        "disaster_id": disaster["id"],
                        "upload_id": upload["id"],
                        "source": "drone",
                        "object_class": cls_name,
                        "confidence": None,
                        "bbox": None,  # Never invent bounding boxes
                        "frame_index": annotated_frames[0]["frame_index"],
                        "video_timestamp_sec": annotated_frames[0]["timestamp_sec"],
                        "latitude": lat,
                        "longitude": lon,
                        "timestamp": now,
                        "damage_status": "gemini_observation_unvalidated",
                        "georeferencing_method": georef_method,
                        "location_accuracy_status": acc_status,
                        "detection_method": "gemini_visual_interpretation_fallback",
                        "is_validated_detection": False,
                        "annotated_media_url": annotated_frames[0]["image_url"],
                        "notes": f"Approx count: {count}. {note} (Not a validated CV bounding-box detection).",
                        "data_origin": upload.get("data_origin", "real_upload"),
                    }
                )
            damage_assessments.append(
                {
                    "id": f"dmg-{uuid.uuid4().hex[:8]}",
                    "disaster_id": disaster["id"],
                    "upload_id": upload["id"],
                    "source": "drone",
                    "category": "road_condition",
                    "assessment_summary": str(g_res.get("road_condition") or g_res.get("damage_summary") or "Requires field verification"),
                    "severity": str(g_res.get("severity") or "unknown").lower(),
                    "confidence_level": str(g_res.get("confidence_level") or "low").lower(),
                    "uncertainty_note": "Generated via Gemini visual fallback (YOLO unavailable). Requires field verification.",
                    "requires_field_verification": True,
                    "evidence_type": "gemini_visual_interpretation_fallback",
                    "affected_area_pct": None,
                    "latitude": upload.get("latitude"),
                    "longitude": upload.get("longitude"),
                    "visual_overlay_url": annotated_frames[0]["image_url"],
                    "data_origin": upload.get("data_origin", "real_upload"),
                    "created_at": now,
                }
            )
        else:
            gemini_fallback_notes.append(g_err or "Gemini fallback unavailable")
    elif sample_frame_paths:
        # Optional Gemini context assessment on top of YOLO detections
        prompt = (
            f"Analyze these drone frames for disaster '{disaster['name']}' ({disaster['disaster_type']}). "
            f"YOLO detected {len(detections_out)} object(s). Summarize observable building damage, road conditions, and flood indicators. "
            "Respond strictly in JSON with keys: building_damage_summary, road_condition_summary, severity (critical|severe|moderate|minor|unknown), "
            "confidence_level (high|medium|low|uncertain)."
        )
        g_res, g_err = gemini_service.generate_json(prompt, images=sample_frame_paths)
        if g_res is not None:
            damage_assessments.append(
                {
                    "id": f"dmg-{uuid.uuid4().hex[:8]}",
                    "disaster_id": disaster["id"],
                    "upload_id": upload["id"],
                    "source": "drone",
                    "category": "road_condition",
                    "assessment_summary": str(g_res.get("road_condition_summary") or "Requires field verification"),
                    "severity": str(g_res.get("severity") or "unknown").lower(),
                    "confidence_level": str(g_res.get("confidence_level") or "medium").lower(),
                    "uncertainty_note": "Derived from UAV visual context; requires field verification.",
                    "requires_field_verification": True,
                    "evidence_type": "gemini_visual_interpretation",
                    "affected_area_pct": None,
                    "latitude": upload.get("latitude"),
                    "longitude": upload.get("longitude"),
                    "visual_overlay_url": annotated_frames[0]["image_url"],
                    "data_origin": upload.get("data_origin", "real_upload"),
                    "created_at": now,
                }
            )
        elif g_err:
            gemini_fallback_notes.append(g_err)

    return {
        "run_id": run_id,
        "detector_mode": detector_mode,
        "used_gemini_fallback": used_gemini_fallback,
        "fallback_notes": gemini_fallback_notes,
        "frames_extracted": len(annotated_frames),
        "annotated_frames": annotated_frames,
        "annotated_video_url": annotated_video_url,
        "detections": detections_out,
        "damage_assessments": damage_assessments,
    }

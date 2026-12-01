from __future__ import annotations

import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from app.database import (
    list_affected_zones,
    list_damage_assessments,
    list_detections,
    list_facilities,
    list_uploads,
    utc_now_iso,
)
from app.services.gemini_service import gemini_service
from app.services.spatial_service import (
    assess_road_accessibility,
    fetch_osm_facilities_near,
    rank_nearby_facilities,
)


def run_multi_agent_coordination(
    disaster: dict[str, Any], include_gemini_reasoning: bool = True
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Executes the 5-agent + Main Coordinator pipeline:
      1. Detection Agent
      2. Damage Assessment Agent
      3. Spatial Intelligence Agent
      4. Priority Assessment Agent
      5. Emergency Response Agent
      + Main Coordinator (consistency verification & unified report)
    Uses at most ONE consolidated Gemini call when enabled to avoid wasted quota.
    """
    disaster_id = disaster["id"]
    now = utc_now_iso()

    uploads = list_uploads(disaster_id)
    detections = list_detections(disaster_id=disaster_id)
    assessments = list_damage_assessments(disaster_id=disaster_id)
    zones = list_affected_zones(disaster_id=disaster_id)
    stored_facilities = list_facilities(disaster_id=disaster_id)

    # ---- Agent 1: Image Interpretation & Detection Agent ----
    counts_by_class = dict(Counter(d["object_class"] for d in detections))
    validated_count = sum(1 for d in detections if d.get("is_validated_detection", True))
    unvalidated_count = len(detections) - validated_count
    georef_count = sum(
        1 for d in detections if d.get("latitude") is not None and d.get("longitude") is not None
    )
    detection_agent_out = {
        "agent": "Image Interpretation & Detection Agent",
        "uploads_reviewed": len(uploads),
        "total_detections": len(detections),
        "validated_cv_detections": validated_count,
        "unvalidated_ai_observations": unvalidated_count,
        "georeferenced_detections": georef_count,
        "counts_by_class": counts_by_class,
        "uncertainty": (
            "No detections recorded yet."
            if not detections
            else (
                f"{unvalidated_count} unvalidated observation(s) without CV bounding boxes; "
                f"{len(detections) - georef_count} detection(s) lack georeferenced coordinates."
            )
        ),
    }

    # ---- Agent 2: Damage Assessment Agent ----
    severe_items = [
        a for a in assessments if a.get("severity") in {"critical", "severe"}
    ]
    needs_verification = sum(
        1 for a in assessments if a.get("requires_field_verification", True)
    )
    damage_agent_out = {
        "agent": "Damage Assessment Agent",
        "total_assessments": len(assessments),
        "critical_or_severe_count": len(severe_items),
        "requiring_field_verification": needs_verification,
        "categories_covered": sorted({a["category"] for a in assessments}),
        "highlights": [a["assessment_summary"] for a in assessments[:4]],
    }

    # ---- Agent 3: Spatial Intelligence Agent ----
    center_lat = disaster.get("center_lat")
    center_lon = disaster.get("center_lon")
    if (center_lat is None or center_lon is None) and georef_count > 0:
        geo_dets = [d for d in detections if d.get("latitude") is not None]
        center_lat = sum(float(d["latitude"]) for d in geo_dets) / len(geo_dets)
        center_lon = sum(float(d["longitude"]) for d in geo_dets) / len(geo_dets)

    live_osm_facilities: list[dict[str, Any]] = []
    osm_status = "skipped_no_coordinates"
    if center_lat is not None and center_lon is not None and disaster.get("data_origin") != "simulated_demo":
        live_osm_facilities, osm_status = fetch_osm_facilities_near(float(center_lat), float(center_lon))

    all_facilities = stored_facilities + live_osm_facilities
    accessibility_summary = assess_road_accessibility(
        center_lat, center_lon, assessments, zones
    )
    spatial_agent_out = {
        "agent": "Spatial Intelligence Agent",
        "anchor_coordinates": (
            {"latitude": round(float(center_lat), 6), "longitude": round(float(center_lon), 6)}
            if center_lat is not None and center_lon is not None
            else None
        ),
        "facilities_indexed": len(all_facilities),
        "osm_query_status": osm_status,
        "affected_zones_count": len(zones),
        "road_accessibility_assessment": accessibility_summary,
    }

    # ---- Agent 4 & 5: Priority & Emergency Response Clustering ----
    # Group georeferenced detections/assessments into actionable sector clusters
    clusters: list[dict[str, Any]] = []
    geo_dets = [d for d in detections if d.get("latitude") is not None and d.get("longitude") is not None]
    if geo_dets:
        # Simple spatial grouping by ~0.005 deg (~550m) grid cell
        buckets: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for d in geo_dets:
            key = (int(round(float(d["latitude"]) * 200)), int(round(float(d["longitude"]) * 200)))
            buckets.setdefault(key, []).append(d)
        for (_, _), items in buckets.items():
            c_lat = round(sum(float(i["latitude"]) for i in items) / len(items), 6)
            c_lon = round(sum(float(i["longitude"]) for i in items) / len(items), 6)
            cls_counts = Counter(i["object_class"] for i in items)
            people_cnt = cls_counts.get("person", 0)
            vehicle_cnt = sum(cls_counts.get(v, 0) for v in ("car", "truck", "bus", "motorcycle"))
            if people_cnt > 0:
                prio = "high"
                why = f"{people_cnt} person(s) detected in disaster sector; immediate life-safety verification required."
                action = "Dispatch reconnaissance/rescue team with shallow-water or high-clearance capability to verify safety and evacuate if stranded."
                resources = ["Rescue & triage team", "Communications check", "Light watercraft / high-clearance vehicle (subject to local availability)"]
            elif vehicle_cnt > 0 or severe_items:
                prio = "medium"
                why = f"{vehicle_cnt} vehicle(s) detected; potential route obstruction or stranded motorists."
                action = "Inspect roadway passability, verify no occupants remain in vehicles, and establish emergency route detour."
                resources = ["Route reconnaissance unit", "Traffic diversion support"]
            else:
                prio = "low"
                why = "Non-human objects detected without confirmed life-safety hazard."
                action = "Continue monitoring via periodic drone/satellite pass."
                resources = ["Scheduled aerial monitoring"]

            nearby = rank_nearby_facilities(c_lat, c_lon, all_facilities, max_results=3)
            route_note = assess_road_accessibility(c_lat, c_lon, assessments, zones)
            clusters.append(
                {
                    "location_name": f"Sector ({c_lat:.4f}, {c_lon:.4f})",
                    "priority": prio,
                    "latitude": c_lat,
                    "longitude": c_lon,
                    "what_detected": ", ".join(f"{cnt} {cls}" for cls, cnt in cls_counts.items()),
                    "where_detected": f"Estimated coordinates {c_lat}°N, {c_lon}°E ({items[0].get('georeferencing_method', 'unknown')})",
                    "why_important": why,
                    "recommended_action": action,
                    "additional_info_needed": "On-ground verification of water depth, structural safety, and exact headcount.",
                    "suggested_resources": resources,
                    "nearby_facilities": [
                        {
                            "name": f["name"],
                            "facility_type": f["facility_type"],
                            "distance_km": f.get("distance_km"),
                        }
                        for f in nearby
                    ],
                    "accessible_route_note": route_note,
                    "uncertainty_flags": [
                        f"Georef status: {items[0].get('location_accuracy_status', 'unvalidated')}",
                        "Decision support only — requires human commander verification",
                    ],
                }
            )
    else:
        # Fallback sector when detections are un-georeferenced or only damage assessments exist
        prio = "high" if severe_items else ("medium" if assessments or detections else "low")
        nearby = (
            rank_nearby_facilities(float(center_lat), float(center_lon), all_facilities, max_results=3)
            if center_lat is not None and center_lon is not None
            else []
        )
        clusters.append(
            {
                "location_name": f"{disaster['region']} (Un-georeferenced / Scene Level)",
                "priority": prio,
                "latitude": center_lat,
                "longitude": center_lon,
                "what_detected": (
                    ", ".join(f"{cnt} {cls}" for cls, cnt in counts_by_class.items())
                    or f"{len(assessments)} damage assessment record(s), 0 object detections"
                ),
                "where_detected": (
                    f"Region anchor {center_lat:.4f}, {center_lon:.4f} (detections lack individual GPS tags)"
                    if center_lat is not None and center_lon is not None
                    else "Not georeferenced — manual location or GeoTIFF/EXIF GPS needed"
                ),
                "why_important": (
                    "Severe damage indicators or unverified flood observations present; lack of precise GPS increases dispatch uncertainty."
                    if severe_items
                    else "Initial imagery uploaded; requires georeferencing or field confirmation before dispatch."
                ),
                "recommended_action": "Attach GPS/GeoTIFF reference coordinates or dispatch initial aerial reconnaissance to pinpoint affected blocks.",
                "additional_info_needed": "GPS coordinates, water depth / structural inspection, and road passability confirmation.",
                "suggested_resources": ["Field reconnaissance unit", "Manual georeferencing check"],
                "nearby_facilities": [
                    {
                        "name": f["name"],
                        "facility_type": f["facility_type"],
                        "distance_km": f.get("distance_km"),
                    }
                    for f in nearby
                ],
                "accessible_route_note": accessibility_summary,
                "uncertainty_flags": [
                    "Insufficient georeferencing metadata for pinpoint dispatch",
                    "Requires field verification",
                ],
            }
        )

    # ---- Consistency checks by Main Coordinator ----
    inconsistencies: list[str] = []
    if detections and georef_count == 0:
        inconsistencies.append(
            "All detections lack GPS/GeoTIFF coordinates — spatial facility proximity cannot be computed accurately until georeferenced."
        )
    if severe_items and not detections:
        inconsistencies.append(
            "Damage assessments flag severe/critical impact, yet zero object detections exist — recommend running drone object detection over affected zones."
        )
    if unvalidated_count > 0:
        inconsistencies.append(
            f"{unvalidated_count} detection(s) came from unvalidated Gemini visual fallback without bounding boxes."
        )
    if any(u.get("data_origin") == "simulated_demo" for u in uploads):
        inconsistencies.append(
            "Dataset contains simulated demonstration records — clearly separated from real field operations."
        )

    # ---- Optional single consolidated Gemini reasoning refinement ----
    used_gemini = False
    gemini_model_used = None
    gemini_reasoning = None
    if include_gemini_reasoning and gemini_service.is_configured:
        context_payload = {
            "disaster": {
                "name": disaster["name"],
                "type": disaster["disaster_type"],
                "region": disaster["region"],
                "data_origin": disaster.get("data_origin"),
            },
            "detection_agent": detection_agent_out,
            "damage_agent": damage_agent_out,
            "spatial_agent": spatial_agent_out,
            "preliminary_sectors": clusters[:5],
            "inconsistencies": inconsistencies,
        }
        sample_images: list[Path] = []
        for u in uploads:
            if u.get("data_origin") == "real_upload" and u.get("source_type") in ("satellite", "drone"):
                p = Path(u.get("stored_path", ""))
                if p.exists() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}:
                    sample_images.append(p)
            if len(sample_images) >= 2:
                break

        prompt = (
            "You are the Main Coordinator of a 5-agent disaster intelligence system "
            "(Image Interpretation & Detection, Damage Assessment, Spatial Intelligence, Priority Assessment, Emergency Response). "
            "Review the factual evidence (and attached imagery if present) below. NEVER invent coordinates, facilities, resources, or detections not present in the input. "
            "If evidence is missing, explicitly state 'Requires field verification'. "
            "Return strict JSON with keys: "
            "coordinator_headline (string), overall_severity (critical|severe|moderate|low|uncertain), "
            "visual_interpretation_note (string), "
            "key_findings (array of 3-5 concise strings), "
            "priority_rationale (string), "
            "response_guidance (string), "
            "additional_inconsistencies (array of strings). "
            f"Evidence JSON: {context_payload}"
        )
        g_out, g_err = gemini_service.generate_json(prompt, images=sample_images or None)
        if g_out is not None:
            used_gemini = True
            gemini_model_used = gemini_service.model_name
            gemini_reasoning = g_out
            if g_out.get("visual_interpretation_note"):
                detection_agent_out["gemini_visual_interpretation"] = g_out["visual_interpretation_note"]
            extra_inc = g_out.get("additional_inconsistencies") or []
            if isinstance(extra_inc, list):
                inconsistencies.extend(str(x) for x in extra_inc if x)
        elif g_err:
            inconsistencies.append(f"Gemini coordinator reasoning skipped: {g_err}")

    priority_agent_out = {
        "agent": "Priority Assessment Agent",
        "high_priority_count": sum(1 for c in clusters if c["priority"] == "high"),
        "medium_priority_count": sum(1 for c in clusters if c["priority"] == "medium"),
        "low_priority_count": sum(1 for c in clusters if c["priority"] == "low"),
        "rationale": (
            (gemini_reasoning or {}).get("priority_rationale")
            or "Priorities assigned deterministically by human presence, severe damage overlap, and road accessibility uncertainty."
        ),
    }

    response_agent_out = {
        "agent": "Emergency Response Agent",
        "recommendations_generated": len(clusters),
        "guidance": (
            (gemini_reasoning or {}).get("response_guidance")
            or "All response recommendations remain decision support requiring human command verification and live resource confirmation."
        ),
    }

    coordinator_summary = {
        "headline": (
            (gemini_reasoning or {}).get("coordinator_headline")
            or f"Multi-agent synthesis for {disaster['name']}"
        ),
        "overall_severity": (
            (gemini_reasoning or {}).get("overall_severity")
            or ("severe" if severe_items or any(c["priority"] == "high" for c in clusters) else "moderate")
        ),
        "data_origin_notice": (
            "Simulated demonstration dataset"
            if disaster.get("data_origin") == "simulated_demo"
            else "Live uploaded operational analysis (decision support — verify in field)"
        ),
        "key_findings": (
            (gemini_reasoning or {}).get("key_findings")
            or [
                f"Detections: {len(detections)} total ({georef_count} georeferenced).",
                f"Damage assessments: {len(assessments)} ({len(severe_items)} critical/severe).",
                f"Priority sectors generated: {len(clusters)}.",
            ]
        ),
    }

    agent_run = {
        "id": f"agent-{uuid.uuid4().hex[:8]}",
        "disaster_id": disaster_id,
        "agent_outputs": {
            "detection_agent": detection_agent_out,
            "damage_agent": damage_agent_out,
            "spatial_agent": spatial_agent_out,
            "priority_agent": priority_agent_out,
            "emergency_response_agent": response_agent_out,
        },
        "coordinator_summary": coordinator_summary,
        "inconsistencies_flagged": inconsistencies,
        "used_gemini": used_gemini,
        "model_name": gemini_model_used or "deterministic-coordinator-fallback",
        "data_origin": disaster.get("data_origin", "real_upload"),
        "created_at": now,
    }

    response_plans = [
        {
            "id": f"plan-{uuid.uuid4().hex[:8]}",
            "disaster_id": disaster_id,
            **c,
            "requires_human_verification": True,
            "data_origin": disaster.get("data_origin", "real_upload"),
            "created_at": now,
        }
        for c in clusters
    ]

    return agent_run, response_plans

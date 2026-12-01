from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

from app.config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS disasters (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                disaster_type TEXT NOT NULL,
                region TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                center_lat REAL,
                center_lon REAL,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                created_at TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS uploads (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                media_category TEXT NOT NULL,
                source_type TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                disaster_type TEXT NOT NULL,
                location_name TEXT,
                has_geospatial_metadata INTEGER NOT NULL DEFAULT 0,
                geospatial_format TEXT,
                latitude REAL,
                longitude REAL,
                altitude_m REAL,
                camera_heading_deg REAL,
                camera_pitch_deg REAL,
                focal_length_mm REAL,
                sensor_width_mm REAL,
                image_width INTEGER,
                image_height INTEGER,
                geo_bounds_json TEXT,
                crs TEXT,
                pair_group_id TEXT,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                uploaded_at TEXT NOT NULL,
                metadata_summary_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS detections (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                upload_id TEXT,
                source TEXT NOT NULL,
                object_class TEXT NOT NULL,
                confidence REAL,
                bbox_json TEXT,
                frame_index INTEGER,
                video_timestamp_sec REAL,
                latitude REAL,
                longitude REAL,
                timestamp TEXT NOT NULL,
                damage_status TEXT NOT NULL DEFAULT 'unassessed',
                georeferencing_method TEXT NOT NULL DEFAULT 'not_georeferenced',
                location_accuracy_status TEXT NOT NULL DEFAULT 'not_georeferenced',
                detection_method TEXT NOT NULL DEFAULT 'yolo',
                is_validated_detection INTEGER NOT NULL DEFAULT 1,
                annotated_media_url TEXT,
                notes TEXT,
                data_origin TEXT NOT NULL DEFAULT 'real_upload'
            );

            CREATE TABLE IF NOT EXISTS damage_assessments (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                upload_id TEXT,
                source TEXT NOT NULL,
                category TEXT NOT NULL,
                assessment_summary TEXT NOT NULL,
                severity TEXT NOT NULL,
                confidence_level TEXT NOT NULL,
                uncertainty_note TEXT NOT NULL,
                requires_field_verification INTEGER NOT NULL DEFAULT 1,
                evidence_type TEXT NOT NULL,
                affected_area_pct REAL,
                latitude REAL,
                longitude REAL,
                visual_overlay_url TEXT,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS affected_zones (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                name TEXT NOT NULL,
                zone_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                confidence_level TEXT NOT NULL,
                geometry_json TEXT NOT NULL,
                area_sq_km REAL,
                description TEXT NOT NULL,
                requires_field_verification INTEGER NOT NULL DEFAULT 1,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS facilities (
                id TEXT PRIMARY KEY,
                disaster_id TEXT,
                name TEXT NOT NULL,
                facility_type TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                address TEXT,
                capacity_note TEXT,
                source TEXT NOT NULL DEFAULT 'osm_or_demo',
                data_origin TEXT NOT NULL DEFAULT 'real_upload'
            );

            CREATE TABLE IF NOT EXISTS agent_runs (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                agent_outputs_json TEXT NOT NULL,
                coordinator_summary_json TEXT NOT NULL,
                inconsistencies_json TEXT NOT NULL DEFAULT '[]',
                used_gemini INTEGER NOT NULL DEFAULT 0,
                model_name TEXT,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS response_plans (
                id TEXT PRIMARY KEY,
                disaster_id TEXT NOT NULL,
                location_name TEXT NOT NULL,
                priority TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                what_detected TEXT NOT NULL,
                where_detected TEXT NOT NULL,
                why_important TEXT NOT NULL,
                recommended_action TEXT NOT NULL,
                additional_info_needed TEXT NOT NULL,
                suggested_resources_json TEXT NOT NULL DEFAULT '[]',
                nearby_facilities_json TEXT NOT NULL DEFAULT '[]',
                accessible_route_note TEXT NOT NULL,
                uncertainty_flags_json TEXT NOT NULL DEFAULT '[]',
                requires_human_verification INTEGER NOT NULL DEFAULT 1,
                data_origin TEXT NOT NULL DEFAULT 'real_upload',
                created_at TEXT NOT NULL
            );
            """
        )


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


# ---- Disasters ----
def insert_disaster(record: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO disasters (id, name, disaster_type, region, status, center_lat, center_lon, data_origin, created_at, notes)
            VALUES (:id, :name, :disaster_type, :region, :status, :center_lat, :center_lon, :data_origin, :created_at, :notes)
            """,
            record,
        )
    return record


def list_disasters() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM disasters ORDER BY created_at DESC").fetchall()
        return [_row_to_dict(r) for r in rows]


def get_disaster(disaster_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM disasters WHERE id = ?", (disaster_id,)).fetchone()
        return _row_to_dict(row) if row else None


# ---- Uploads ----
def insert_upload(record: dict[str, Any]) -> dict[str, Any]:
    db_rec = {
        **record,
        "has_geospatial_metadata": 1 if record.get("has_geospatial_metadata") else 0,
        "geo_bounds_json": json.dumps(record.get("geo_bounds")) if record.get("geo_bounds") is not None else None,
        "metadata_summary_json": json.dumps(record.get("metadata_summary", {})),
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO uploads (
                id, disaster_id, filename, stored_path, media_category, source_type,
                mime_type, file_size_bytes, disaster_type, location_name,
                has_geospatial_metadata, geospatial_format, latitude, longitude,
                altitude_m, camera_heading_deg, camera_pitch_deg, focal_length_mm,
                sensor_width_mm, image_width, image_height, geo_bounds_json, crs,
                pair_group_id, data_origin, uploaded_at, metadata_summary_json
            ) VALUES (
                :id, :disaster_id, :filename, :stored_path, :media_category, :source_type,
                :mime_type, :file_size_bytes, :disaster_type, :location_name,
                :has_geospatial_metadata, :geospatial_format, :latitude, :longitude,
                :altitude_m, :camera_heading_deg, :camera_pitch_deg, :focal_length_mm,
                :sensor_width_mm, :image_width, :image_height, :geo_bounds_json, :crs,
                :pair_group_id, :data_origin, :uploaded_at, :metadata_summary_json
            )
            """,
            db_rec,
        )
    return record


def _hydrate_upload(row: sqlite3.Row) -> dict[str, Any]:
    d = _row_to_dict(row)
    d["has_geospatial_metadata"] = bool(d.get("has_geospatial_metadata"))
    d["geo_bounds"] = json.loads(d.pop("geo_bounds_json")) if d.get("geo_bounds_json") else None
    d["metadata_summary"] = json.loads(d.pop("metadata_summary_json") or "{}")
    return d


def list_uploads(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM uploads WHERE disaster_id = ? ORDER BY uploaded_at DESC",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM uploads ORDER BY uploaded_at DESC").fetchall()
        return [_hydrate_upload(r) for r in rows]


def get_upload(upload_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
        return _hydrate_upload(row) if row else None


# ---- Detections ----
def insert_detections(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not records:
        return []
    with get_conn() as conn:
        for rec in records:
            db_rec = {
                **rec,
                "bbox_json": json.dumps(rec.get("bbox")) if rec.get("bbox") is not None else None,
                "is_validated_detection": 1 if rec.get("is_validated_detection", True) else 0,
            }
            conn.execute(
                """
                INSERT INTO detections (
                    id, disaster_id, upload_id, source, object_class, confidence,
                    bbox_json, frame_index, video_timestamp_sec, latitude, longitude,
                    timestamp, damage_status, georeferencing_method,
                    location_accuracy_status, detection_method, is_validated_detection,
                    annotated_media_url, notes, data_origin
                ) VALUES (
                    :id, :disaster_id, :upload_id, :source, :object_class, :confidence,
                    :bbox_json, :frame_index, :video_timestamp_sec, :latitude, :longitude,
                    :timestamp, :damage_status, :georeferencing_method,
                    :location_accuracy_status, :detection_method, :is_validated_detection,
                    :annotated_media_url, :notes, :data_origin
                )
                """,
                db_rec,
            )
    return records


def _hydrate_detection(row: sqlite3.Row) -> dict[str, Any]:
    d = _row_to_dict(row)
    d["bbox"] = json.loads(d.pop("bbox_json")) if d.get("bbox_json") else None
    d["is_validated_detection"] = bool(d.get("is_validated_detection", 1))
    return d


def list_detections(
    disaster_id: Optional[str] = None,
    upload_id: Optional[str] = None,
    georeferenced_only: bool = False,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if disaster_id:
        clauses.append("disaster_id = ?")
        params.append(disaster_id)
    if upload_id:
        clauses.append("upload_id = ?")
        params.append(upload_id)
    if georeferenced_only:
        clauses.append("latitude IS NOT NULL AND longitude IS NOT NULL")

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM detections {where} ORDER BY timestamp DESC", params
        ).fetchall()
        return [_hydrate_detection(r) for r in rows]


def get_detection(detection_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM detections WHERE id = ?", (detection_id,)).fetchone()
        return _hydrate_detection(row) if row else None


def update_detection_location(
    detection_id: str,
    latitude: float,
    longitude: float,
    georef_method: str,
    accuracy_status: str,
    notes: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE detections
            SET latitude = ?, longitude = ?, georeferencing_method = ?,
                location_accuracy_status = ?, notes = COALESCE(?, notes)
            WHERE id = ?
            """,
            (latitude, longitude, georef_method, accuracy_status, notes, detection_id),
        )
    return get_detection(detection_id)


# ---- Damage Assessments ----
def insert_damage_assessments(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not records:
        return []
    with get_conn() as conn:
        for rec in records:
            db_rec = {
                **rec,
                "requires_field_verification": 1 if rec.get("requires_field_verification", True) else 0,
            }
            conn.execute(
                """
                INSERT INTO damage_assessments (
                    id, disaster_id, upload_id, source, category, assessment_summary,
                    severity, confidence_level, uncertainty_note,
                    requires_field_verification, evidence_type, affected_area_pct,
                    latitude, longitude, visual_overlay_url, data_origin, created_at
                ) VALUES (
                    :id, :disaster_id, :upload_id, :source, :category, :assessment_summary,
                    :severity, :confidence_level, :uncertainty_note,
                    :requires_field_verification, :evidence_type, :affected_area_pct,
                    :latitude, :longitude, :visual_overlay_url, :data_origin, :created_at
                )
                """,
                db_rec,
            )
    return records


def list_damage_assessments(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM damage_assessments WHERE disaster_id = ? ORDER BY created_at DESC",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM damage_assessments ORDER BY created_at DESC"
            ).fetchall()
        out = []
        for r in rows:
            d = _row_to_dict(r)
            d["requires_field_verification"] = bool(d.get("requires_field_verification", 1))
            out.append(d)
        return out


# ---- Affected Zones ----
def insert_affected_zones(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not records:
        return []
    with get_conn() as conn:
        for rec in records:
            db_rec = {
                **rec,
                "geometry_json": json.dumps(rec["geometry"]),
                "requires_field_verification": 1 if rec.get("requires_field_verification", True) else 0,
            }
            conn.execute(
                """
                INSERT INTO affected_zones (
                    id, disaster_id, name, zone_type, severity, confidence_level,
                    geometry_json, area_sq_km, description,
                    requires_field_verification, data_origin, created_at
                ) VALUES (
                    :id, :disaster_id, :name, :zone_type, :severity, :confidence_level,
                    :geometry_json, :area_sq_km, :description,
                    :requires_field_verification, :data_origin, :created_at
                )
                """,
                db_rec,
            )
    return records


def list_affected_zones(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM affected_zones WHERE disaster_id = ? ORDER BY created_at DESC",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM affected_zones ORDER BY created_at DESC"
            ).fetchall()
        out = []
        for r in rows:
            d = _row_to_dict(r)
            d["geometry"] = json.loads(d.pop("geometry_json"))
            d["requires_field_verification"] = bool(d.get("requires_field_verification", 1))
            out.append(d)
        return out


# ---- Facilities ----
def upsert_facilities(records: list[dict[str, Any]]) -> None:
    if not records:
        return
    with get_conn() as conn:
        for rec in records:
            conn.execute(
                """
                INSERT OR REPLACE INTO facilities (
                    id, disaster_id, name, facility_type, latitude, longitude,
                    address, capacity_note, source, data_origin
                ) VALUES (
                    :id, :disaster_id, :name, :facility_type, :latitude, :longitude,
                    :address, :capacity_note, :source, :data_origin
                )
                """,
                rec,
            )


def list_facilities(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM facilities WHERE disaster_id = ? OR disaster_id IS NULL",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM facilities").fetchall()
        return [_row_to_dict(r) for r in rows]


# ---- Agent Runs & Response Plans ----
def insert_agent_run(record: dict[str, Any]) -> dict[str, Any]:
    db_rec = {
        **record,
        "agent_outputs_json": json.dumps(record.get("agent_outputs", {})),
        "coordinator_summary_json": json.dumps(record.get("coordinator_summary", {})),
        "inconsistencies_json": json.dumps(record.get("inconsistencies_flagged", [])),
        "used_gemini": 1 if record.get("used_gemini") else 0,
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO agent_runs (
                id, disaster_id, agent_outputs_json, coordinator_summary_json,
                inconsistencies_json, used_gemini, model_name, data_origin, created_at
            ) VALUES (
                :id, :disaster_id, :agent_outputs_json, :coordinator_summary_json,
                :inconsistencies_json, :used_gemini, :model_name, :data_origin, :created_at
            )
            """,
            db_rec,
        )
    return record


def list_agent_runs(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM agent_runs WHERE disaster_id = ? ORDER BY created_at DESC",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM agent_runs ORDER BY created_at DESC"
            ).fetchall()
        out = []
        for r in rows:
            d = _row_to_dict(r)
            d["agent_outputs"] = json.loads(d.pop("agent_outputs_json"))
            d["coordinator_summary"] = json.loads(d.pop("coordinator_summary_json"))
            d["inconsistencies_flagged"] = json.loads(d.pop("inconsistencies_json") or "[]")
            d["used_gemini"] = bool(d.get("used_gemini"))
            out.append(d)
        return out


def replace_response_plans_for_disaster(
    disaster_id: str, plans: list[dict[str, Any]], origin: Optional[str] = None
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if origin:
            conn.execute(
                "DELETE FROM response_plans WHERE disaster_id = ? AND data_origin = ?",
                (disaster_id, origin),
            )
        else:
            conn.execute("DELETE FROM response_plans WHERE disaster_id = ?", (disaster_id,))
        for rec in plans:
            db_rec = {
                **rec,
                "suggested_resources_json": json.dumps(rec.get("suggested_resources", [])),
                "nearby_facilities_json": json.dumps(rec.get("nearby_facilities", [])),
                "uncertainty_flags_json": json.dumps(rec.get("uncertainty_flags", [])),
                "requires_human_verification": 1 if rec.get("requires_human_verification", True) else 0,
            }
            conn.execute(
                """
                INSERT INTO response_plans (
                    id, disaster_id, location_name, priority, latitude, longitude,
                    what_detected, where_detected, why_important, recommended_action,
                    additional_info_needed, suggested_resources_json, nearby_facilities_json,
                    accessible_route_note, uncertainty_flags_json,
                    requires_human_verification, data_origin, created_at
                ) VALUES (
                    :id, :disaster_id, :location_name, :priority, :latitude, :longitude,
                    :what_detected, :where_detected, :why_important, :recommended_action,
                    :additional_info_needed, :suggested_resources_json, :nearby_facilities_json,
                    :accessible_route_note, :uncertainty_flags_json,
                    :requires_human_verification, :data_origin, :created_at
                )
                """,
                db_rec,
            )
    return plans


def list_response_plans(disaster_id: Optional[str] = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if disaster_id:
            rows = conn.execute(
                "SELECT * FROM response_plans WHERE disaster_id = ? ORDER BY created_at DESC",
                (disaster_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM response_plans ORDER BY created_at DESC"
            ).fetchall()
        out = []
        for r in rows:
            d = _row_to_dict(r)
            d["suggested_resources"] = json.loads(d.pop("suggested_resources_json") or "[]")
            d["nearby_facilities"] = json.loads(d.pop("nearby_facilities_json") or "[]")
            d["uncertainty_flags"] = json.loads(d.pop("uncertainty_flags_json") or "[]")
            d["requires_human_verification"] = bool(d.get("requires_human_verification", 1))
            out.append(d)
        return out


def clear_simulated_demo_data() -> None:
    tables = [
        "disasters",
        "uploads",
        "detections",
        "damage_assessments",
        "affected_zones",
        "facilities",
        "agent_runs",
        "response_plans",
    ]
    with get_conn() as conn:
        for table in tables:
            conn.execute(f"DELETE FROM {table} WHERE data_origin = 'simulated_demo'")

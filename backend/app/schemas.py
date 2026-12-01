from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


DataOrigin = Literal["real_upload", "simulated_demo"]
SourceType = Literal["satellite", "drone"]
MediaCategory = Literal[
    "satellite_image",
    "satellite_before",
    "satellite_after",
    "satellite_geotiff",
    "drone_image",
    "drone_video",
]
ConfidenceLevel = Literal["high", "medium", "low", "uncertain"]
PriorityLevel = Literal["high", "medium", "low"]


class DisasterRecord(BaseModel):
    id: str
    name: str
    disaster_type: str
    region: str
    status: str = "active"
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    data_origin: DataOrigin = "real_upload"
    created_at: str
    notes: Optional[str] = None


class CreateDisasterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    disaster_type: str = Field(default="flood", min_length=2, max_length=60)
    region: str = Field(..., min_length=2, max_length=160)
    center_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    center_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    notes: Optional[str] = None


class UploadedFileRecord(BaseModel):
    id: str
    disaster_id: str
    filename: str
    stored_path: str
    media_category: MediaCategory
    source_type: SourceType
    mime_type: str
    file_size_bytes: int
    disaster_type: str
    location_name: Optional[str] = None
    has_geospatial_metadata: bool = False
    geospatial_format: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    altitude_m: Optional[float] = None
    camera_heading_deg: Optional[float] = None
    camera_pitch_deg: Optional[float] = None
    focal_length_mm: Optional[float] = None
    sensor_width_mm: Optional[float] = None
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    geo_bounds: Optional[dict[str, Any]] = None
    crs: Optional[str] = None
    pair_group_id: Optional[str] = None
    data_origin: DataOrigin = "real_upload"
    uploaded_at: str
    metadata_summary: dict[str, Any] = Field(default_factory=dict)


class DetectionRecord(BaseModel):
    id: str
    disaster_id: str
    upload_id: Optional[str] = None
    source: SourceType
    object_class: str
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    bbox: Optional[list[float]] = None  # [x1, y1, x2, y2] in pixels
    frame_index: Optional[int] = None
    video_timestamp_sec: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timestamp: str
    damage_status: str = "unassessed"
    georeferencing_method: str = "not_georeferenced"
    location_accuracy_status: str = "not_georeferenced"
    detection_method: str = "yolo"
    is_validated_detection: bool = True
    annotated_media_url: Optional[str] = None
    notes: Optional[str] = None
    data_origin: DataOrigin = "real_upload"


class ManualGeorefRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    notes: Optional[str] = None


class ReferencePointPair(BaseModel):
    detection_id: str
    ref_lat: float = Field(..., ge=-90, le=90)
    ref_lon: float = Field(..., ge=-180, le=180)


class AccuracyEvalRequest(BaseModel):
    pairs: list[ReferencePointPair] = Field(..., min_length=1)


class AccuracyEvalResult(BaseModel):
    evaluated_count: int
    mean_positional_error_m: float
    max_positional_error_m: float
    min_positional_error_m: float
    within_10m_target: bool
    details: list[dict[str, Any]]


class DamageAssessmentRecord(BaseModel):
    id: str
    disaster_id: str
    upload_id: Optional[str] = None
    source: SourceType
    category: str  # building_damage, infrastructure_damage, flood_extent, road_condition
    assessment_summary: str
    severity: str  # critical, severe, moderate, minor, unknown
    confidence_level: ConfidenceLevel
    uncertainty_note: str
    requires_field_verification: bool = True
    evidence_type: str  # visual_interpretation, pixel_differencing, model_prediction
    affected_area_pct: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    visual_overlay_url: Optional[str] = None
    data_origin: DataOrigin = "real_upload"
    created_at: str


class AffectedZoneRecord(BaseModel):
    id: str
    disaster_id: str
    name: str
    zone_type: str  # flood_extent, structural_damage, road_closure, high_density_alert
    severity: str
    confidence_level: ConfidenceLevel
    geometry: dict[str, Any]  # GeoJSON Polygon/MultiPolygon
    area_sq_km: Optional[float] = None
    description: str
    requires_field_verification: bool = True
    data_origin: DataOrigin = "real_upload"
    created_at: str


class FacilityRecord(BaseModel):
    id: str
    name: str
    facility_type: str  # hospital, emergency_shelter, fire_station, helipad
    latitude: float
    longitude: float
    address: Optional[str] = None
    capacity_note: Optional[str] = None
    source: str = "osm_or_demo"
    distance_km: Optional[float] = None
    data_origin: DataOrigin = "real_upload"


class SatelliteAnalysisRequest(BaseModel):
    disaster_id: str
    upload_id: str
    before_upload_id: Optional[str] = None
    run_gemini_interpretation: bool = True


class DroneAnalysisRequest(BaseModel):
    disaster_id: str
    upload_id: str
    frame_interval_sec: float = Field(default=1.5, ge=0.2, le=30.0)
    max_frames: int = Field(default=12, ge=1, le=60)
    confidence_threshold: float = Field(default=0.25, ge=0.05, le=0.95)
    use_gemini_fallback_if_needed: bool = True


class AgentAnalysisRequest(BaseModel):
    disaster_id: str
    include_gemini_reasoning: bool = True


class ResponseRecommendation(BaseModel):
    id: str
    disaster_id: str
    location_name: str
    priority: PriorityLevel
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    what_detected: str
    where_detected: str
    why_important: str
    recommended_action: str
    additional_info_needed: str
    suggested_resources: list[str] = Field(default_factory=list)
    nearby_facilities: list[dict[str, Any]] = Field(default_factory=list)
    accessible_route_note: str
    uncertainty_flags: list[str] = Field(default_factory=list)
    requires_human_verification: bool = True
    data_origin: DataOrigin = "real_upload"
    created_at: str


class AgentRunRecord(BaseModel):
    id: str
    disaster_id: str
    agent_outputs: dict[str, Any]
    coordinator_summary: dict[str, Any]
    inconsistencies_flagged: list[str] = Field(default_factory=list)
    used_gemini: bool = False
    model_name: Optional[str] = None
    data_origin: DataOrigin = "real_upload"
    created_at: str

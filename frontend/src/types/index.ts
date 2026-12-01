export type DataOrigin = 'real_upload' | 'simulated_demo'
export type SourceType = 'satellite' | 'drone'
export type PriorityLevel = 'high' | 'medium' | 'low'

export interface HealthResponse {
  status: string
  service: string
  timestamp: string
  gemini_configured: boolean
  gemini_model: string
  yolo_mode: string
  max_upload_size_mb: number
}

export interface DisasterRecord {
  id: string
  name: string
  disaster_type: string
  region: string
  status: string
  center_lat?: number | null
  center_lon?: number | null
  data_origin: DataOrigin
  created_at: string
  notes?: string | null
}

export interface UploadedFileRecord {
  id: string
  disaster_id: string
  filename: string
  stored_path: string
  media_category: string
  source_type: SourceType
  mime_type: string
  file_size_bytes: number
  disaster_type: string
  location_name?: string | null
  has_geospatial_metadata: boolean
  geospatial_format?: string | null
  latitude?: number | null
  longitude?: number | null
  altitude_m?: number | null
  camera_heading_deg?: number | null
  camera_pitch_deg?: number | null
  focal_length_mm?: number | null
  sensor_width_mm?: number | null
  image_width?: number | null
  image_height?: number | null
  geo_bounds?: Record<string, number> | null
  crs?: string | null
  pair_group_id?: string | null
  data_origin: DataOrigin
  uploaded_at: string
  metadata_summary: Record<string, unknown>
}

export interface DetectionRecord {
  id: string
  disaster_id: string
  upload_id?: string | null
  source: SourceType
  object_class: string
  confidence?: number | null
  bbox?: number[] | null
  frame_index?: number | null
  video_timestamp_sec?: number | null
  latitude?: number | null
  longitude?: number | null
  timestamp: string
  damage_status: string
  georeferencing_method: string
  location_accuracy_status: string
  detection_method: string
  is_validated_detection: boolean
  annotated_media_url?: string | null
  notes?: string | null
  data_origin: DataOrigin
}

export interface DamageAssessmentRecord {
  id: string
  disaster_id: string
  upload_id?: string | null
  source: SourceType
  category: string
  assessment_summary: string
  severity: string
  confidence_level: string
  uncertainty_note: string
  requires_field_verification: boolean
  evidence_type: string
  affected_area_pct?: number | null
  latitude?: number | null
  longitude?: number | null
  visual_overlay_url?: string | null
  data_origin: DataOrigin
  created_at: string
}

export interface AffectedZoneRecord {
  id: string
  disaster_id: string
  name: string
  zone_type: string
  severity: string
  confidence_level: string
  geometry: {
    type: string
    coordinates: number[][][]
  }
  area_sq_km?: number | null
  description: string
  requires_field_verification: boolean
  data_origin: DataOrigin
  created_at: string
}

export interface FacilityRecord {
  id: string
  name: string
  facility_type: string
  latitude: number
  longitude: number
  address?: string | null
  capacity_note?: string | null
  source: string
  distance_km?: number | null
  data_origin: DataOrigin
}

export interface ResponseRecommendation {
  id: string
  disaster_id: string
  location_name: string
  priority: PriorityLevel
  latitude?: number | null
  longitude?: number | null
  what_detected: string
  where_detected: string
  why_important: string
  recommended_action: string
  additional_info_needed: string
  suggested_resources: string[]
  nearby_facilities: Array<{
    name: string
    facility_type: string
    distance_km?: number | null
  }>
  accessible_route_note: string
  uncertainty_flags: string[]
  requires_human_verification: boolean
  data_origin: DataOrigin
  created_at: string
}

export interface AgentRunRecord {
  id: string
  disaster_id: string
  agent_outputs: Record<string, Record<string, unknown>>
  coordinator_summary: {
    headline?: string
    overall_severity?: string
    data_origin_notice?: string
    key_findings?: string[]
  }
  inconsistencies_flagged: string[]
  used_gemini: boolean
  model_name?: string | null
  data_origin: DataOrigin
  created_at: string
}

export interface OverviewResponse {
  totals: {
    total_assessments: number
    satellite_images: number
    drone_videos: number
    drone_images: number
    detected_objects: number
    georeferenced_objects: number
    affected_zones: number
    high_priority_locations: number
  }
  real_counts: Record<string, number>
  demo_counts: Record<string, number>
  recent_assessments: DamageAssessmentRecord[]
  recent_uploads: UploadedFileRecord[]
  latest_recommendations: ResponseRecommendation[]
  latest_agent_run: AgentRunRecord | null
}

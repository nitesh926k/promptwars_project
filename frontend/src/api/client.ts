import type {
  AffectedZoneRecord,
  AgentRunRecord,
  DamageAssessmentRecord,
  DetectionRecord,
  DisasterRecord,
  FacilityRecord,
  HealthResponse,
  OverviewResponse,
  ResponseRecommendation,
  UploadedFileRecord,
} from '../types'

const rawEnvBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '')

export const API_BASE_URL = rawEnvBaseUrl || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')

export function resolveMediaUrl(path?: string | null): string | null {
  if (!path) return null
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  if (!API_BASE_URL) return path
  return `${API_BASE_URL}${path.startsWith('/') ? '' : '/'}${path}`
}

function buildUrl(path: string): string {
  if (!API_BASE_URL) {
    throw new Error(
      'Frontend API URL is not configured (VITE_API_BASE_URL is empty in production build). Set VITE_API_BASE_URL in Vercel and redeploy.'
    )
  }
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE_URL}${normalizedPath}`
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = buildUrl(path)
  const method = (init?.method || 'GET').toUpperCase()
  const maxAttempts = method === 'GET' ? 3 : 1

  let lastError: unknown = null
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    let res: Response
    try {
      res = await fetch(url, {
        ...init,
        headers: {
          ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
          ...init?.headers,
        },
      })
    } catch (err) {
      lastError = err
      if (attempt < maxAttempts) {
        await sleep(attempt * 1500)
        continue
      }
      const msg = err instanceof Error ? err.message : String(err)
      throw new Error(
        `Network/CORS error reaching ${url} (${msg}). If Render free tier is waking from sleep, wait ~30s and retry; otherwise verify VITE_API_BASE_URL (${API_BASE_URL}) and Render CORS.`
      )
    }

    if (!res.ok) {
      if (res.status >= 502 && res.status <= 504 && attempt < maxAttempts) {
        await sleep(attempt * 1500)
        continue
      }
      let detail = `HTTP ${res.status} (${res.statusText || 'Error'}) from ${url}`
      try {
        const errJson = await res.json()
        detail = errJson.detail || JSON.stringify(errJson)
      } catch {
        const txt = await res.text()
        if (txt) detail = `${detail}: ${txt.slice(0, 180)}`
      }
      throw new Error(detail)
    }

    return res.json() as Promise<T>
  }

  throw new Error(
    `Request to ${url} failed: ${lastError instanceof Error ? lastError.message : String(lastError)}`
  )
}

export const api = {
  health: () => request<HealthResponse>('/health'),
  healthGemini: () =>
    request<{ configured: boolean; reachable: boolean; model: string; message: string }>(
      '/health/gemini'
    ),

  loadDemo: () => request<Record<string, unknown>>('/demo/load', { method: 'POST' }),
  clearDemo: () => request<Record<string, unknown>>('/demo/clear', { method: 'DELETE' }),

  overview: (disasterId?: string) =>
    request<OverviewResponse>(
      `/overview${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  listDisasters: () => request<DisasterRecord[]>('/disasters'),
  createDisaster: (payload: {
    name: string
    disaster_type: string
    region: string
    center_lat?: number | null
    center_lon?: number | null
    notes?: string
  }) =>
    request<DisasterRecord>('/disasters', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listUploads: (disasterId?: string) =>
    request<UploadedFileRecord[]>(
      `/uploads${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  uploadWithProgress: (
    formData: FormData,
    onProgress: (pct: number) => void
  ): Promise<{ upload: UploadedFileRecord; disaster: DisasterRecord }> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      let uploadUrl: string
      try {
        uploadUrl = buildUrl('/uploads')
      } catch (err) {
        reject(err instanceof Error ? err : new Error(String(err)))
        return
      }
      xhr.open('POST', uploadUrl)
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable) {
          onProgress(Math.round((ev.loaded / ev.total) * 100))
        }
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText))
          } catch {
            reject(new Error('Invalid JSON returned from server'))
          }
        } else {
          try {
            const err = JSON.parse(xhr.responseText)
            reject(new Error(err.detail || `Upload failed (${xhr.status})`))
          } catch {
            reject(new Error(`Upload failed (${xhr.status})`))
          }
        }
      }
      xhr.onerror = () =>
        reject(
          new Error(
            `Network/CORS error while uploading file to ${uploadUrl}. Check backend reachability and file size limits.`
          )
        )
      xhr.send(formData)
    }),

  analyseSatellite: (payload: {
    disaster_id: string
    upload_id: string
    before_upload_id?: string | null
    run_gemini_interpretation: boolean
  }) =>
    request<{
      run_id: string
      comparison_mode: string
      changed_area_pct: number
      water_candidate_pct: number
      visual_overlay_url: string
      used_gemini: boolean
      gemini_error?: string | null
      damage_assessments: DamageAssessmentRecord[]
      affected_zones: AffectedZoneRecord[]
    }>('/analysis/satellite', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyseDrone: (payload: {
    disaster_id: string
    upload_id: string
    frame_interval_sec: number
    max_frames: number
    confidence_threshold: number
    use_gemini_fallback_if_needed: boolean
  }) =>
    request<{
      run_id: string
      detector_mode: string
      used_gemini_fallback: boolean
      fallback_notes: string[]
      frames_extracted: number
      annotated_frames: Array<{
        frame_index: number
        timestamp_sec: number
        image_url: string
        detection_count: number
      }>
      annotated_video_url?: string | null
      detections: DetectionRecord[]
      damage_assessments: DamageAssessmentRecord[]
    }>('/analysis/drone', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listDetections: (disasterId?: string) =>
    request<DetectionRecord[]>(
      `/detections${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  manualGeoref: (
    detectionId: string,
    payload: { latitude: number; longitude: number; notes?: string }
  ) =>
    request<DetectionRecord>(`/detections/${encodeURIComponent(detectionId)}/georef`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  evaluateAccuracy: (
    pairs: Array<{ detection_id: string; ref_lat: number; ref_lon: number }>
  ) =>
    request<{
      evaluated_count: number
      mean_positional_error_m: number
      max_positional_error_m: number
      min_positional_error_m: number
      within_10m_target: boolean
      details: Array<Record<string, unknown>>
    }>('/georef/evaluate-accuracy', {
      method: 'POST',
      body: JSON.stringify({ pairs }),
    }),

  listLocations: (disasterId?: string) =>
    request<{
      disasters: DisasterRecord[]
      detections: DetectionRecord[]
      affected_zones: AffectedZoneRecord[]
      damage_points: DamageAssessmentRecord[]
    }>(
      `/locations${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  listFacilities: (params: {
    disasterId?: string
    lat?: number
    lon?: number
    queryOsm?: boolean
  }) => {
    const qs = new URLSearchParams()
    if (params.disasterId) qs.set('disaster_id', params.disasterId)
    if (params.lat !== undefined) qs.set('lat', String(params.lat))
    if (params.lon !== undefined) qs.set('lon', String(params.lon))
    if (params.queryOsm) qs.set('query_osm', 'true')
    return request<{ facilities: FacilityRecord[]; osm_status: string }>(
      `/facilities?${qs.toString()}`
    )
  },

  listDamageAssessments: (disasterId?: string) =>
    request<DamageAssessmentRecord[]>(
      `/damage-assessments${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  runAgents: (payload: { disaster_id: string; include_gemini_reasoning: boolean }) =>
    request<{ agent_run: AgentRunRecord; response_plans: ResponseRecommendation[] }>(
      '/agents/analyse',
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  listAgentRuns: (disasterId?: string) =>
    request<AgentRunRecord[]>(
      `/agents/runs${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  listResponsePlans: (disasterId?: string) =>
    request<ResponseRecommendation[]>(
      `/response-plans${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
    ),

  getCsvExportUrl: (disasterId?: string) =>
    API_BASE_URL
      ? `${API_BASE_URL}/reports/csv${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
      : '#',

  getGeoJsonExportUrl: (disasterId?: string) =>
    API_BASE_URL
      ? `${API_BASE_URL}/reports/geojson${disasterId ? `?disaster_id=${encodeURIComponent(disasterId)}` : ''}`
      : '#',
}

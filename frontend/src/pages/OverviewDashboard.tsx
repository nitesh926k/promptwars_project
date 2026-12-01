import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Eye,
  Film,
  Layers,
  MapPin,
  Satellite,
  Sparkles,
  UploadCloud,
} from 'lucide-react'
import { DisasterMap } from '../components/DisasterMap'
import { EmptyState } from '../components/EmptyState'
import { OriginBadge, SeverityBadge } from '../components/StatusBadge'
import type {
  AffectedZoneRecord,
  DamageAssessmentRecord,
  DetectionRecord,
  FacilityRecord,
  OverviewResponse,
} from '../types'
import type { NavTab } from '../components/Layout'

interface OverviewDashboardProps {
  overview: OverviewResponse | null
  detections: DetectionRecord[]
  zones: AffectedZoneRecord[]
  damagePoints: DamageAssessmentRecord[]
  facilities: FacilityRecord[]
  loading: boolean
  onNavigate: (tab: NavTab) => void
  onLoadDemo: () => Promise<void>
}

export function OverviewDashboard({
  overview,
  detections,
  zones,
  damagePoints,
  facilities,
  loading,
  onNavigate,
  onLoadDemo,
}: OverviewDashboardProps) {
  if (loading && !overview) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="h-28 animate-pulse rounded-xl border border-navy-700 bg-navy-900" />
        ))}
      </div>
    )
  }

  const t = overview?.totals || {
    total_assessments: 0,
    satellite_images: 0,
    drone_videos: 0,
    drone_images: 0,
    detected_objects: 0,
    georeferenced_objects: 0,
    affected_zones: 0,
    high_priority_locations: 0,
  }
  const hasAnyData =
    t.total_assessments + t.satellite_images + t.drone_videos + t.drone_images + t.detected_objects > 0

  const kpis = [
    {
      label: 'Total Assessments',
      value: t.total_assessments,
      sub: 'Damage & change records',
      icon: CheckCircle2,
      accent: 'text-cyan-400',
    },
    {
      label: 'Satellite Imagery',
      value: t.satellite_images,
      sub: 'Optical & GeoTIFF inputs',
      icon: Satellite,
      accent: 'text-blue-400',
    },
    {
      label: 'Drone Videos / Images',
      value: `${t.drone_videos} / ${t.drone_images}`,
      sub: 'UAV video & still media',
      icon: Film,
      accent: 'text-indigo-400',
    },
    {
      label: 'Detected Objects',
      value: t.detected_objects,
      sub: `${t.georeferenced_objects} georeferenced`,
      icon: Eye,
      accent: 'text-amber-400',
    },
    {
      label: 'Affected Geo Zones',
      value: t.affected_zones,
      sub: 'Flood / damage polygons',
      icon: Layers,
      accent: 'text-cyan-300',
    },
    {
      label: 'High-Priority Locations',
      value: t.high_priority_locations,
      sub: 'Immediate command review',
      icon: AlertTriangle,
      accent: 'text-rose-400',
    },
  ]

  return (
    <div className="space-y-6">
      {/* Header banner separating real vs simulated counts */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:px-5">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white sm:text-lg">
            SENTINEL Command Centre Overview
          </h2>
          <p className="text-xs text-slate-400">
            Real uploaded analyses and simulated demonstration records are tracked and labelled separately.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
          <span className="rounded-md border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-cyan-300">
            Uploaded: {overview?.real_counts?.uploads ?? 0} files / {overview?.real_counts?.detections ?? 0} detections
          </span>
          <span className="rounded-md border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-amber-300">
            Simulated Demo: {overview?.demo_counts?.uploads ?? 0} files / {overview?.demo_counts?.detections ?? 0} detections
          </span>
        </div>
      </div>

      {!hasAnyData && (
        <EmptyState
          icon={Sparkles}
          title="No Disaster Assessments Recorded Yet"
          description="Upload satellite imagery or drone footage in the Data Upload Centre, or load the labelled simulated flood scenario for an instant walkthrough."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <button
                onClick={onLoadDemo}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/20 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30"
              >
                <Sparkles className="h-4 w-4" />
                Load Demo Scenario
              </button>
              <button
                onClick={() => onNavigate('upload')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-navy-600 bg-navy-800 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-navy-700"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Satellite / Drone Data
              </button>
            </div>
          }
        />
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {kpis.map((k) => {
          const Icon = k.icon
          return (
            <div
              key={k.label}
              className="rounded-xl border border-navy-700/80 bg-navy-900 p-4 transition hover:border-cyan-500/35"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{k.label}</span>
                <Icon className={`h-4 w-4 ${k.accent}`} />
              </div>
              <div className="mt-2 font-mono text-2xl font-bold text-white">{k.value}</div>
              <div className="mt-1 text-[11px] text-slate-400">{k.sub}</div>
            </div>
          )
        })}
      </div>

      {/* Geographical Overview Map + Latest Recommendations */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 xl:col-span-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <MapPin className="h-4 w-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-white">Geographical Overview Map</h3>
            </div>
            <button
              onClick={() => onNavigate('map')}
              className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              Open Full Geospatial Engine →
            </button>
          </div>
          <DisasterMap
            detections={detections}
            zones={zones}
            damagePoints={damagePoints}
            facilities={facilities}
            heightClass="h-[360px]"
            showControls={false}
          />
        </div>

        <div className="flex min-w-0 flex-col rounded-xl border border-navy-700/80 bg-navy-900 p-4">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-white">Latest SENTINEL AI Recommendations</h3>
            <button
              onClick={() => onNavigate('response')}
              className="shrink-0 text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              View Planner →
            </button>
          </div>
          <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
            {(overview?.latest_recommendations || []).length === 0 ? (
              <p className="text-xs text-slate-400">
                No SENTINEL AI emergency recommendations yet. Run SENTINEL AI Agents after analysing data.
              </p>
            ) : (
              overview?.latest_recommendations.map((rec) => (
                <div
                  key={rec.id}
                  className="rounded-lg border border-navy-700 bg-navy-950/70 p-3 text-xs"
                >
                  <div className="mb-1.5 flex items-center justify-between gap-2">
                    <SeverityBadge level={rec.priority} />
                    <OriginBadge origin={rec.data_origin} />
                  </div>
                  <div className="font-semibold text-slate-100">{rec.location_name}</div>
                  <p className="mt-1 line-clamp-2 text-slate-400">{rec.recommended_action}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700/80 bg-navy-900 p-4">
          <h3 className="mb-3 text-sm font-semibold text-white">Recent Damage &amp; Change Activity</h3>
          {(overview?.recent_assessments || []).length === 0 ? (
            <p className="text-xs text-slate-400">No analysis activity yet.</p>
          ) : (
            <div className="space-y-2.5">
              {overview?.recent_assessments.map((a) => (
                <div
                  key={a.id}
                  className="flex items-start justify-between gap-3 rounded-lg border border-navy-700 bg-navy-950/70 p-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-semibold uppercase text-cyan-300">
                        {a.category.replace('_', ' ')}
                      </span>
                      <SeverityBadge level={a.severity} />
                      <OriginBadge origin={a.data_origin} />
                    </div>
                    <p className="text-slate-300">{a.assessment_summary}</p>
                    <p className="text-[11px] text-amber-300/90">{a.uncertainty_note}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-navy-700/80 bg-navy-900 p-4">
          <h3 className="mb-3 text-sm font-semibold text-white">Recent Uploaded Datasets</h3>
          {(overview?.recent_uploads || []).length === 0 ? (
            <p className="text-xs text-slate-400">No files uploaded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {overview?.recent_uploads.map((u) => (
                <div
                  key={u.id}
                  className="flex items-center justify-between gap-3 rounded-lg border border-navy-700 bg-navy-950/70 p-3 text-xs"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {u.source_type === 'satellite' ? (
                      <Satellite className="h-4 w-4 shrink-0 text-blue-400" />
                    ) : (
                      <Camera className="h-4 w-4 shrink-0 text-cyan-400" />
                    )}
                    <div className="min-w-0">
                      <div className="truncate font-medium text-slate-100">{u.filename}</div>
                      <div className="text-[11px] text-slate-400">
                        {u.media_category} •{' '}
                        {u.has_geospatial_metadata
                          ? `Geo: ${u.geospatial_format}`
                          : 'No embedded GPS'}
                      </div>
                    </div>
                  </div>
                  <OriginBadge origin={u.data_origin} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

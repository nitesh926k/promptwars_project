import { useMemo, useState } from 'react'
import { Compass, Crosshair, MapPin, Navigation, Ruler } from 'lucide-react'
import { api } from '../api/client'
import { CHENNAI_DEFAULT_CENTER, DisasterMap } from '../components/DisasterMap'
import { OriginBadge } from '../components/StatusBadge'
import type {
  AffectedZoneRecord,
  DamageAssessmentRecord,
  DetectionRecord,
  FacilityRecord,
} from '../types'

interface GeospatialIntelligenceProps {
  selectedDisasterId: string
  detections: DetectionRecord[]
  zones: AffectedZoneRecord[]
  damagePoints: DamageAssessmentRecord[]
  facilities: FacilityRecord[]
  onRefresh: () => Promise<void>
}

export function GeospatialIntelligence({
  selectedDisasterId,
  detections,
  zones,
  damagePoints,
  facilities,
  onRefresh,
}: GeospatialIntelligenceProps) {
  const [mapCenter, setMapCenter] = useState<[number, number]>(CHENNAI_DEFAULT_CENTER)
  const [osmLoading, setOsmLoading] = useState(false)
  const [osmNote, setOsmNote] = useState<string | null>(null)

  // Manual georeferencing form state
  const [editDetId, setEditDetId] = useState('')
  const [manualLat, setManualLat] = useState('')
  const [manualLon, setManualLon] = useState('')
  const [manualSaving, setManualSaving] = useState(false)

  // Accuracy evaluation module state
  const [evalDetId, setEvalDetId] = useState('')
  const [refLat, setRefLat] = useState('')
  const [refLon, setRefLon] = useState('')
  const [evalPairs, setEvalPairs] = useState<
    Array<{ detection_id: string; ref_lat: number; ref_lon: number }>
  >([])
  const [evalResult, setEvalResult] = useState<{
    evaluated_count: number
    mean_positional_error_m: number
    max_positional_error_m: number
    min_positional_error_m: number
    within_10m_target: boolean
    details: Array<Record<string, unknown>>
  } | null>(null)

  const queryLiveOsm = async () => {
    setOsmLoading(true)
    setOsmNote(null)
    try {
      const res = await api.listFacilities({
        disasterId: selectedDisasterId || undefined,
        lat: mapCenter[0],
        lon: mapCenter[1],
        queryOsm: true,
      })
      setOsmNote(
        `Facility query status: ${res.osm_status} (${res.facilities.length} facility records indexed).`
      )
      await onRefresh()
    } catch (err) {
      setOsmNote(err instanceof Error ? err.message : 'OSM query failed')
    } finally {
      setOsmLoading(false)
    }
  }

  const handleManualGeoref = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editDetId || !manualLat || !manualLon) return
    setManualSaving(true)
    try {
      await api.manualGeoref(editDetId, {
        latitude: parseFloat(manualLat),
        longitude: parseFloat(manualLon),
      })
      setManualLat('')
      setManualLon('')
      await onRefresh()
    } finally {
      setManualSaving(false)
    }
  }

  const addEvalPair = () => {
    const targetId = evalDetId || georefDets[0]?.id
    if (!targetId || !refLat || !refLon) return
    setEvalPairs((prev) => [
      ...prev,
      {
        detection_id: targetId,
        ref_lat: parseFloat(refLat),
        ref_lon: parseFloat(refLon),
      },
    ])
    setRefLat('')
    setRefLon('')
  }

  const runAccuracyEval = async () => {
    if (evalPairs.length === 0) return
    const res = await api.evaluateAccuracy(evalPairs)
    setEvalResult(res)
  }

  const georefDets = useMemo(
    () => detections.filter((d) => d.latitude != null && d.longitude != null),
    [detections]
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white sm:text-lg">
            SENTINEL Geospatial Intelligence &amp; Georeferencing
          </h2>
          <p className="text-xs text-slate-400">
            Interactive Leaflet + OpenStreetMap situational map (default centre: Chennai), nearby emergency facilities, manual georeferencing, and ground-truth positional error evaluation.
          </p>
        </div>
        <button
          onClick={queryLiveOsm}
          disabled={osmLoading}
          className="inline-flex min-h-[38px] w-full items-center justify-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/25 disabled:opacity-50 sm:w-auto"
        >
          <Navigation className="h-3.5 w-3.5" />
          {osmLoading
            ? 'Querying OpenStreetMap...'
            : `Query Nearby OSM Facilities (${mapCenter[0].toFixed(3)}, ${mapCenter[1].toFixed(3)})`}
        </button>
      </div>

      {osmNote && (
        <div className="rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {osmNote}
        </div>
      )}

      {/* Map */}
      <div className="min-w-0 rounded-xl border border-navy-700/80 bg-navy-900 p-3 sm:p-4">
        <DisasterMap
          detections={georefDets}
          zones={zones}
          damagePoints={damagePoints}
          facilities={facilities}
          heightClass="h-[320px] sm:h-[400px] lg:h-[460px]"
          showControls={true}
          onCenterChange={(lat, lon) => setMapCenter([lat, lon])}
        />
        <p className="mt-2 text-[11px] text-slate-400">
          Note: Road networks shown on OpenStreetMap tiles do not imply safe passability. Road accessibility is evaluated strictly from aerial/field road-condition evidence.
        </p>
      </div>

      {/* Georeferencing & Accuracy Modules */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Manual Georeferencing */}
        <form
          onSubmit={handleManualGeoref}
          className="space-y-3 rounded-xl border border-navy-700/80 bg-navy-900 p-5"
        >
          <div className="flex items-center gap-2">
            <Crosshair className="h-4 w-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-white">
              Manual Coordinate Assignment (Missing GPS)
            </h3>
          </div>
          <p className="text-xs text-slate-400">
            Detections from imagery without GNSS/GeoTIFF metadata are marked{' '}
            <code className="text-amber-300">not_georeferenced</code> instead of fabricating GPS. Assign verified coordinates here.
          </p>
          <div className="grid gap-2.5 sm:grid-cols-3">
            <select
              value={editDetId}
              onChange={(e) => setEditDetId(e.target.value)}
              className="rounded border border-navy-700 bg-navy-950 px-2.5 py-2 text-xs text-slate-100 sm:col-span-3"
            >
              <option value="">Select detection record...</option>
              {detections.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.id} — {d.object_class} ({d.georeferencing_method})
                </option>
              ))}
            </select>
            <input
              type="number"
              step="any"
              required
              value={manualLat}
              onChange={(e) => setManualLat(e.target.value)}
              placeholder="Latitude"
              className="rounded border border-navy-700 bg-navy-950 px-2.5 py-2 text-xs text-slate-100"
            />
            <input
              type="number"
              step="any"
              required
              value={manualLon}
              onChange={(e) => setManualLon(e.target.value)}
              placeholder="Longitude"
              className="rounded border border-navy-700 bg-navy-950 px-2.5 py-2 text-xs text-slate-100"
            />
            <button
              type="submit"
              disabled={manualSaving || !editDetId}
              className="rounded bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {manualSaving ? 'Saving...' : 'Assign Coordinates'}
            </button>
          </div>
        </form>

        {/* Ground-Truth Positional Accuracy Evaluation */}
        <div className="min-w-0 space-y-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <Ruler className="h-4 w-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-white">
              Positional Accuracy Evaluation Module
            </h3>
          </div>
          <p className="text-xs text-slate-400">
            Compare georeferenced detections against ground-truth reference coordinates to measure mean positional error in metres.
          </p>
          <div className="grid gap-2 sm:grid-cols-4">
            <select
              value={evalDetId || georefDets[0]?.id || ''}
              onChange={(e) => setEvalDetId(e.target.value)}
              className="rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs text-slate-100 sm:col-span-2"
            >
              {georefDets.length === 0 ? (
                <option value="">No georeferenced detections</option>
              ) : (
                georefDets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.id} ({d.object_class})
                  </option>
                ))
              )}
            </select>
            <input
              type="number"
              step="any"
              value={refLat}
              onChange={(e) => setRefLat(e.target.value)}
              placeholder="Ref Lat"
              className="rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs"
            />
            <input
              type="number"
              step="any"
              value={refLon}
              onChange={(e) => setRefLon(e.target.value)}
              placeholder="Ref Lon"
              className="rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={addEvalPair}
              disabled={georefDets.length === 0 || !refLat || !refLon}
              className="rounded border border-navy-600 bg-navy-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-700 disabled:opacity-50"
            >
              + Add Checkpoint ({evalPairs.length})
            </button>
            <button
              type="button"
              onClick={runAccuracyEval}
              disabled={evalPairs.length === 0}
              className="rounded bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              Compute Mean Error (m)
            </button>
            {evalPairs.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setEvalPairs([])
                  setEvalResult(null)
                }}
                className="text-xs text-slate-400 hover:text-slate-200"
              >
                Reset
              </button>
            )}
          </div>
          {evalResult && (
            <div className="rounded-lg border border-cyan-500/35 bg-navy-950 p-3 font-mono text-xs">
              <div className="text-cyan-300">
                Mean Positional Error: <b>{evalResult.mean_positional_error_m} m</b> (min{' '}
                {evalResult.min_positional_error_m} m / max {evalResult.max_positional_error_m} m)
              </div>
              <div className="mt-1 text-[11px] text-slate-300">
                10m Benchmark Met:{' '}
                <span className={evalResult.within_10m_target ? 'text-emerald-400' : 'text-amber-300'}>
                  {evalResult.within_10m_target ? 'YES (Verified on checkpoints)' : 'NO / Exceeds 10m'}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Georeferencing Registry Table */}
      <div className="min-w-0 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-white">
              Georeferencing Registry ({detections.length} detections)
            </h3>
          </div>
          <span className="text-xs text-slate-400">
            <MapPin className="mr-1 inline h-3.5 w-3.5 text-emerald-400" />
            {facilities.length} nearby facilities indexed
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-700 text-[11px] uppercase text-slate-400">
              <tr>
                <th className="py-2 pr-3">Object ID</th>
                <th className="py-2 pr-3">Source / Class</th>
                <th className="py-2 pr-3">Conf</th>
                <th className="py-2 pr-3">Coordinates</th>
                <th className="py-2 pr-3">Georef Method</th>
                <th className="py-2 pr-3">Accuracy Status</th>
                <th className="py-2">Origin</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {detections.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-slate-400">
                    No detection records yet.
                  </td>
                </tr>
              ) : (
                detections.map((d) => (
                  <tr key={d.id} className="text-slate-200">
                    <td className="py-2 pr-3 font-mono text-[11px]">{d.id}</td>
                    <td className="py-2 pr-3">
                      <span className="capitalize font-medium">{d.object_class}</span>{' '}
                      <span className="text-slate-400">({d.source})</span>
                    </td>
                    <td className="py-2 pr-3 font-mono">
                      {d.confidence != null ? `${(d.confidence * 100).toFixed(0)}%` : '—'}
                    </td>
                    <td className="py-2 pr-3 font-mono text-[11px]">
                      {d.latitude != null && d.longitude != null
                        ? `${d.latitude.toFixed(5)}, ${d.longitude.toFixed(5)}`
                        : 'Not georeferenced'}
                    </td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-cyan-300">
                      {d.georeferencing_method}
                    </td>
                    <td className="py-2 pr-3 text-[11px] text-slate-300">
                      {d.location_accuracy_status}
                    </td>
                    <td className="py-2">
                      <OriginBadge origin={d.data_origin} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

import { useState } from 'react'
import { AlertCircle, Cpu, Film, Loader2, Satellite, Video } from 'lucide-react'
import { api, resolveMediaUrl } from '../api/client'
import { OriginBadge, SeverityBadge } from '../components/StatusBadge'
import type {
  DamageAssessmentRecord,
  DetectionRecord,
  UploadedFileRecord,
} from '../types'

interface AIAnalysisCentreProps {
  uploads: UploadedFileRecord[]
  detections: DetectionRecord[]
  assessments: DamageAssessmentRecord[]
  onAnalysisComplete: () => Promise<void>
}

export function AIAnalysisCentre({
  uploads,
  detections,
  assessments,
  onAnalysisComplete,
}: AIAnalysisCentreProps) {
  const [pipelineTab, setPipelineTab] = useState<'satellite' | 'drone'>('satellite')

  // Real uploads only for running CV pipelines
  const realSatUploads = uploads.filter(
    (u) => u.source_type === 'satellite' && u.data_origin === 'real_upload'
  )
  const realDroneUploads = uploads.filter(
    (u) => u.source_type === 'drone' && u.data_origin === 'real_upload'
  )

  const [satTargetId, setSatTargetId] = useState('')
  const [satBeforeId, setSatBeforeId] = useState('')
  const [satUseGemini, setSatUseGemini] = useState(true)
  const [satBusy, setSatBusy] = useState(false)
  const [satError, setSatError] = useState<string | null>(null)
  const [satResult, setSatResult] = useState<{
    comparison_mode: string
    changed_area_pct: number
    water_candidate_pct: number
    visual_overlay_url: string
    used_gemini: boolean
    gemini_error?: string | null
    damage_assessments: DamageAssessmentRecord[]
  } | null>(null)

  const [droneTargetId, setDroneTargetId] = useState('')
  const [frameInterval, setFrameInterval] = useState('1.5')
  const [maxFrames, setMaxFrames] = useState('10')
  const [confThresh, setConfThresh] = useState('0.25')
  const [droneGeminiFallback, setDroneGeminiFallback] = useState(true)
  const [droneBusy, setDroneBusy] = useState(false)
  const [droneError, setDroneError] = useState<string | null>(null)
  const [droneResult, setDroneResult] = useState<{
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
  } | null>(null)

  const runSat = async () => {
    const target = realSatUploads.find((u) => u.id === satTargetId) || realSatUploads[0]
    if (!target) {
      setSatError('Upload a real satellite image in the Data Upload Centre first.')
      return
    }
    setSatBusy(true)
    setSatError(null)
    try {
      const res = await api.analyseSatellite({
        disaster_id: target.disaster_id,
        upload_id: target.id,
        before_upload_id: satBeforeId || null,
        run_gemini_interpretation: satUseGemini,
      })
      setSatResult(res)
      await onAnalysisComplete()
    } catch (err) {
      setSatError(err instanceof Error ? err.message : 'Satellite analysis failed')
    } finally {
      setSatBusy(false)
    }
  }

  const runDrone = async () => {
    const target = realDroneUploads.find((u) => u.id === droneTargetId) || realDroneUploads[0]
    if (!target) {
      setDroneError('Upload a real drone image or video in the Data Upload Centre first.')
      return
    }
    setDroneBusy(true)
    setDroneError(null)
    try {
      const res = await api.analyseDrone({
        disaster_id: target.disaster_id,
        upload_id: target.id,
        frame_interval_sec: parseFloat(frameInterval) || 1.5,
        max_frames: parseInt(maxFrames, 10) || 10,
        confidence_threshold: parseFloat(confThresh) || 0.25,
        use_gemini_fallback_if_needed: droneGeminiFallback,
      })
      setDroneResult(res)
      await onAnalysisComplete()
    } catch (err) {
      setDroneError(err instanceof Error ? err.message : 'Drone analysis failed')
    } finally {
      setDroneBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white sm:text-lg">
            SENTINEL AI Analysis Centre
          </h2>
          <p className="text-xs text-slate-400">
            Separate computer-vision &amp; SENTINEL AI Gemini Vision interpretation pipelines for Satellite imagery and Drone video/images.
          </p>
        </div>
        <div className="flex rounded-lg border border-navy-700 bg-navy-950 p-1">
          <button
            onClick={() => setPipelineTab('satellite')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              pipelineTab === 'satellite'
                ? 'bg-cyan-500/20 text-cyan-300'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Satellite className="h-3.5 w-3.5" />
            Satellite Pipeline
          </button>
          <button
            onClick={() => setPipelineTab('drone')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              pipelineTab === 'drone'
                ? 'bg-cyan-500/20 text-cyan-300'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Video className="h-3.5 w-3.5" />
            Drone (UAV) Pipeline
          </button>
        </div>
      </div>

      {pipelineTab === 'satellite' ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 rounded-xl border border-navy-700/80 bg-navy-900 p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Satellite className="h-4 w-4 text-blue-400" />
              Configure Satellite Change &amp; Damage Analysis
            </h3>
            <div>
              <label className="mb-1 block text-xs text-slate-300">
                Target / After-Event Satellite Image
              </label>
              <select
                value={satTargetId || realSatUploads[0]?.id || ''}
                onChange={(e) => setSatTargetId(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
              >
                {realSatUploads.length === 0 ? (
                  <option value="">No uploaded satellite images yet</option>
                ) : (
                  realSatUploads.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.filename} ({u.media_category})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">
                Optional Before-Event Satellite Image (Pair Comparison)
              </label>
              <select
                value={satBeforeId}
                onChange={(e) => setSatBeforeId(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
              >
                <option value="">None (Single-Image Optical Heuristic)</option>
                {realSatUploads.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.filename} ({u.media_category})
                  </option>
                ))}
              </select>
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={satUseGemini}
                onChange={(e) => setSatUseGemini(e.target.checked)}
                className="rounded border-navy-600 bg-navy-950"
              />
              Enable Gemini Vision damage &amp; road interpretation
            </label>

            {satError && (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
                {satError}
              </div>
            )}

            <button
              onClick={runSat}
              disabled={satBusy || realSatUploads.length === 0}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {satBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Cpu className="h-4 w-4" />}
              {satBusy ? 'Running OpenCV & Gemini Analysis...' : 'Run Satellite Pipeline'}
            </button>
          </div>

          <div className="space-y-4 rounded-xl border border-navy-700/80 bg-navy-900 p-5 lg:col-span-2">
            <h3 className="text-sm font-semibold text-white">Satellite Overlay &amp; Damage Output</h3>
            {!satResult ? (
              <p className="text-xs text-slate-400">
                Run the satellite pipeline on an uploaded image to generate pixel-differencing / water-hue overlays and structured damage assessments.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2 font-mono text-xs">
                  <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-cyan-300">
                    Mode: {satResult.comparison_mode}
                  </span>
                  <span className="rounded border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-amber-300">
                    Changed Pixels: {satResult.changed_area_pct}%
                  </span>
                  <span className="rounded border border-blue-500/35 bg-blue-500/10 px-2.5 py-1 text-blue-300">
                    Water-Hue Candidate: {satResult.water_candidate_pct}%
                  </span>
                </div>
                {satResult.gemini_error && (
                  <div className="flex items-center gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 text-xs text-amber-300">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    <span>Gemini note: {satResult.gemini_error}</span>
                  </div>
                )}
                {resolveMediaUrl(satResult.visual_overlay_url) && (
                  <div className="overflow-hidden rounded-lg border border-navy-700 bg-black">
                    <img
                      src={resolveMediaUrl(satResult.visual_overlay_url) || ''}
                      alt="Satellite change overlay"
                      className="max-h-[360px] w-full object-contain"
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 rounded-xl border border-navy-700/80 bg-navy-900 p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Film className="h-4 w-4 text-cyan-400" />
              Configure Drone Detection Pipeline
            </h3>
            <div>
              <label className="mb-1 block text-xs text-slate-300">
                Uploaded Drone Video or Image
              </label>
              <select
                value={droneTargetId || realDroneUploads[0]?.id || ''}
                onChange={(e) => setDroneTargetId(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
              >
                {realDroneUploads.length === 0 ? (
                  <option value="">No uploaded drone media yet</option>
                ) : (
                  realDroneUploads.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.filename} ({u.media_category})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">Interval (s)</label>
                <input
                  type="number"
                  step="0.5"
                  value={frameInterval}
                  onChange={(e) => setFrameInterval(e.target.value)}
                  className="w-full rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">Max Frames</label>
                <input
                  type="number"
                  value={maxFrames}
                  onChange={(e) => setMaxFrames(e.target.value)}
                  className="w-full rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">Conf ≥</label>
                <input
                  type="number"
                  step="0.05"
                  value={confThresh}
                  onChange={(e) => setConfThresh(e.target.value)}
                  className="w-full rounded border border-navy-700 bg-navy-950 px-2 py-1.5 text-xs"
                />
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={droneGeminiFallback}
                onChange={(e) => setDroneGeminiFallback(e.target.checked)}
                className="rounded border-navy-600 bg-navy-950"
              />
              Use Gemini Vision fallback if YOLO weights unavailable (no invented boxes)
            </label>

            {droneError && (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
                {droneError}
              </div>
            )}

            <button
              onClick={runDrone}
              disabled={droneBusy || realDroneUploads.length === 0}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {droneBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Cpu className="h-4 w-4" />}
              {droneBusy ? 'Extracting Frames & Detecting...' : 'Run Drone Pipeline'}
            </button>
          </div>

          <div className="space-y-4 rounded-xl border border-navy-700/80 bg-navy-900 p-5 lg:col-span-2">
            <h3 className="text-sm font-semibold text-white">Annotated Frames &amp; Detections</h3>
            {!droneResult ? (
              <p className="text-xs text-slate-400">
                Select an uploaded drone image or MP4 video to extract OpenCV frames, run object detection, draw bounding boxes &amp; timestamps, and georeference eligible objects.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                  <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-cyan-300">
                    Detector: {droneResult.detector_mode}
                  </span>
                  <span className="rounded border border-blue-500/35 bg-blue-500/10 px-2.5 py-1 text-blue-300">
                    Frames Extracted: {droneResult.frames_extracted}
                  </span>
                  <span className="rounded border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                    Records: {droneResult.detections.length}
                  </span>
                  {droneResult.used_gemini_fallback && (
                    <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-amber-300">
                      Gemini Visual Fallback (Unvalidated — No BBoxes)
                    </span>
                  )}
                </div>

                {droneResult.detector_mode === 'unavailable' && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 text-xs text-amber-300">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <div>
                      <span className="font-semibold">Local YOLO weights not installed:</span>{' '}
                      Bounding boxes are not fabricated.
                      {droneResult.used_gemini_fallback
                        ? ' Using Gemini Vision observations (labelled unvalidated).'
                        : ''}
                      {droneResult.fallback_notes.length > 0 && (
                        <div className="mt-1 text-amber-200/90">
                          Notes: {droneResult.fallback_notes.join(' | ')}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {droneResult.annotated_video_url && (
                  <div className="flex items-center justify-between rounded-lg border border-navy-700 bg-navy-950 p-3 text-xs">
                    <span>Annotated MP4 Video Generated</span>
                    <a
                      href={resolveMediaUrl(droneResult.annotated_video_url) || '#'}
                      download
                      className="rounded border border-cyan-500/40 bg-cyan-500/15 px-3 py-1 font-semibold text-cyan-300 hover:bg-cyan-500/25"
                    >
                      Download Annotated MP4
                    </a>
                  </div>
                )}

                <div className="grid gap-3 sm:grid-cols-2">
                  {droneResult.annotated_frames.slice(0, 6).map((f) => (
                    <div
                      key={f.frame_index}
                      className="overflow-hidden rounded-lg border border-navy-700 bg-navy-950"
                    >
                      <img
                        src={resolveMediaUrl(f.image_url) || ''}
                        alt={`Frame ${f.frame_index}`}
                        className="h-44 w-full object-cover"
                      />
                      <div className="flex justify-between px-2.5 py-1.5 font-mono text-[11px] text-slate-300">
                        <span>t={f.timestamp_sec}s (frame {f.frame_index})</span>
                        <span>{f.detection_count} CV boxes</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Damage Assessments & Detection Table */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-700/80 bg-navy-900 p-5">
          <h3 className="mb-3 text-sm font-semibold text-white">
            Damage Assessments ({assessments.length})
          </h3>
          <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {assessments.length === 0 ? (
              <p className="text-xs text-slate-400">No damage assessments recorded yet.</p>
            ) : (
              assessments.map((a) => (
                <div
                  key={a.id}
                  className="rounded-lg border border-navy-700 bg-navy-950/75 p-3 text-xs space-y-1.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold uppercase text-cyan-300">
                        {a.category.replace('_', ' ')}
                      </span>
                      <SeverityBadge level={a.severity} />
                    </div>
                    <OriginBadge origin={a.data_origin} />
                  </div>
                  <p className="text-slate-200">{a.assessment_summary}</p>
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-amber-300">
                    <span>Confidence: {a.confidence_level}</span>
                    {a.requires_field_verification && <span>• Requires field verification</span>}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
          <h3 className="mb-3 text-sm font-semibold text-white">
            Object Detections &amp; Observations ({detections.length})
          </h3>
          <div className="max-h-80 overflow-x-auto overflow-y-auto">
            {detections.length === 0 ? (
              <p className="text-xs text-slate-400">No detections recorded yet.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="border-b border-navy-700 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-2">Class</th>
                    <th className="py-2 pr-2">Conf</th>
                    <th className="py-2 pr-2">Method</th>
                    <th className="py-2 pr-2">Coords</th>
                    <th className="py-2">Origin</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-800">
                  {detections.map((d) => (
                    <tr key={d.id} className="text-slate-200">
                      <td className="py-2 pr-2 font-semibold capitalize">{d.object_class}</td>
                      <td className="py-2 pr-2 font-mono">
                        {d.confidence != null ? `${(d.confidence * 100).toFixed(0)}%` : 'N/A'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px] text-slate-400">
                        {d.is_validated_detection ? d.detection_method : 'AI observation (unvalidated)'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-[11px]">
                        {d.latitude != null && d.longitude != null
                          ? `${d.latitude.toFixed(4)}, ${d.longitude.toFixed(4)}`
                          : 'Not georef'}
                      </td>
                      <td className="py-2">
                        <OriginBadge origin={d.data_origin} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

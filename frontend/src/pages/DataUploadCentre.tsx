import { useState } from 'react'
import { CheckCircle2, FileWarning, MapPin, UploadCloud } from 'lucide-react'
import { api } from '../api/client'
import { OriginBadge } from '../components/StatusBadge'
import type { DisasterRecord, UploadedFileRecord } from '../types'

interface DataUploadCentreProps {
  disasters: DisasterRecord[]
  uploads: UploadedFileRecord[]
  selectedDisasterId: string
  onUploaded: (disasterId: string) => Promise<void>
}

const MEDIA_CATEGORIES = [
  { value: 'satellite_image', label: 'Satellite Image (Single)' },
  { value: 'satellite_before', label: 'Satellite — Before Event' },
  { value: 'satellite_after', label: 'Satellite — After Event' },
  { value: 'satellite_geotiff', label: 'Satellite GeoTIFF' },
  { value: 'drone_image', label: 'Drone (UAV) Image' },
  { value: 'drone_video', label: 'Drone (UAV) Video (MP4/MOV)' },
]

export function DataUploadCentre({
  disasters,
  uploads,
  selectedDisasterId,
  onUploaded,
}: DataUploadCentreProps) {
  const [file, setFile] = useState<File | null>(null)
  const [disasterId, setDisasterId] = useState(
    selectedDisasterId && !selectedDisasterId.startsWith('demo-') ? selectedDisasterId : '__new__'
  )
  const [newDisasterName, setNewDisasterName] = useState('')
  const [disasterType, setDisasterType] = useState('flood')
  const [mediaCategory, setMediaCategory] = useState('drone_image')
  const [locationName, setLocationName] = useState('')
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [altitudeM, setAltitudeM] = useState('')
  const [headingDeg, setHeadingDeg] = useState('')
  const [pitchDeg, setPitchDeg] = useState('-90')
  const [focalMm, setFocalMm] = useState('')
  const [sensorWidthMm, setSensorWidthMm] = useState('')
  const [pairGroupId, setPairGroupId] = useState('')

  const [progress, setProgress] = useState<number>(0)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const handleFileChange = (f: File | null) => {
    setFile(f)
    setError(null)
    setSuccessMsg(null)
    if (!f) return
    const lower = f.name.toLowerCase()
    if (lower.endsWith('.mp4') || lower.endsWith('.mov') || lower.endsWith('.avi')) {
      setMediaCategory('drone_video')
    } else if (lower.endsWith('.tif') || lower.endsWith('.tiff') || lower.endsWith('.geotiff')) {
      setMediaCategory('satellite_geotiff')
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) {
      setError('Please select a file to upload.')
      return
    }
    setUploading(true)
    setProgress(0)
    setError(null)
    setSuccessMsg(null)

    try {
      const fd = new FormData()
      fd.append('file', file)
      if (disasterId !== '__new__') {
        fd.append('disaster_id', disasterId)
      } else if (newDisasterName.trim()) {
        fd.append('disaster_name', newDisasterName.trim())
      }
      fd.append('media_category', mediaCategory)
      fd.append('disaster_type', disasterType)
      if (locationName.trim()) fd.append('location_name', locationName.trim())
      if (latitude.trim()) fd.append('latitude', latitude.trim())
      if (longitude.trim()) fd.append('longitude', longitude.trim())
      if (altitudeM.trim()) fd.append('altitude_m', altitudeM.trim())
      if (headingDeg.trim()) fd.append('camera_heading_deg', headingDeg.trim())
      if (pitchDeg.trim()) fd.append('camera_pitch_deg', pitchDeg.trim())
      if (focalMm.trim()) fd.append('focal_length_mm', focalMm.trim())
      if (sensorWidthMm.trim()) fd.append('sensor_width_mm', sensorWidthMm.trim())
      if (pairGroupId.trim()) fd.append('pair_group_id', pairGroupId.trim())

      const res = await api.uploadWithProgress(fd, setProgress)
      setSuccessMsg(
        `Uploaded "${res.upload.filename}" (${
          res.upload.has_geospatial_metadata
            ? `Geospatial metadata detected: ${res.upload.geospatial_format}`
            : 'No GPS/GeoTIFF metadata — accepted for visual analysis'
        }).`
      )
      setFile(null)
      setDisasterId(res.disaster.id)
      await onUploaded(res.disaster.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  const realDisasters = disasters.filter((d) => d.data_origin === 'real_upload')

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <h2 className="text-base font-semibold text-white sm:text-lg">
          SENTINEL Data Upload Centre
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Upload satellite images, before/after pairs, GeoTIFF files, drone images, and drone videos (JPG, PNG, MP4, MOV, TIFF/GeoTIFF, GeoJSON). Standard images without GPS metadata are accepted and clearly marked.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <form
          onSubmit={handleSubmit}
          className="min-w-0 space-y-4 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5 lg:col-span-3"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Target Incident
              </label>
              <select
                value={disasterId}
                onChange={(e) => setDisasterId(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              >
                <option value="__new__">+ Create New Incident Automatically</option>
                {realDisasters.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.region})
                  </option>
                ))}
              </select>
            </div>

            {disasterId === '__new__' && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  New Incident Name (optional)
                </label>
                <input
                  type="text"
                  value={newDisasterName}
                  onChange={(e) => setNewDisasterName(e.target.value)}
                  placeholder="e.g. Brahmaputra Sector Flood Assessment"
                  className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Media Category
              </label>
              <select
                value={mediaCategory}
                onChange={(e) => setMediaCategory(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              >
                {MEDIA_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Disaster Type
              </label>
              <select
                value={disasterType}
                onChange={(e) => setDisasterType(e.target.value)}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              >
                <option value="flood">Flood</option>
                <option value="cyclone">Cyclone / Storm Surge</option>
                <option value="landslide">Landslide</option>
                <option value="earthquake">Earthquake</option>
                <option value="wildfire">Wildfire</option>
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-1">
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Location Name
              </label>
              <input
                type="text"
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                placeholder="Sector / Ward / Bridge"
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Latitude (optional)
              </label>
              <input
                type="number"
                step="any"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                placeholder="e.g. 26.1745"
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Longitude (optional)
              </label>
              <input
                type="number"
                step="any"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                placeholder="e.g. 91.7458"
                className="w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Optional Drone / Camera calibration & pair group */}
          <div className="rounded-lg border border-navy-700/70 bg-navy-950/60 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Optional Drone Telemetry &amp; Camera Calibration / Satellite Pair
            </p>
            <div className="grid gap-3 sm:grid-cols-3">
              <input
                type="number"
                step="any"
                value={altitudeM}
                onChange={(e) => setAltitudeM(e.target.value)}
                placeholder="Altitude (m), e.g. 60"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                value={headingDeg}
                onChange={(e) => setHeadingDeg(e.target.value)}
                placeholder="Heading (deg), e.g. 15"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                value={pitchDeg}
                onChange={(e) => setPitchDeg(e.target.value)}
                placeholder="Pitch (deg), -90=nadir"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                value={focalMm}
                onChange={(e) => setFocalMm(e.target.value)}
                placeholder="Focal length (mm)"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="number"
                step="any"
                value={sensorWidthMm}
                onChange={(e) => setSensorWidthMm(e.target.value)}
                placeholder="Sensor width (mm)"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
              <input
                type="text"
                value={pairGroupId}
                onChange={(e) => setPairGroupId(e.target.value)}
                placeholder="Pair Group ID (optional)"
                className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100"
              />
            </div>
          </div>

          {/* File drop zone */}
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-navy-700 bg-navy-950/50 px-4 py-6 text-center transition hover:border-cyan-500/50">
            <UploadCloud className="mb-2 h-8 w-8 text-cyan-400" />
            <span className="text-xs font-semibold text-slate-200">
              {file ? file.name : 'Click to select satellite image, GeoTIFF, drone image, or MP4 video'}
            </span>
            <span className="mt-1 text-[11px] text-slate-400">
              {file
                ? `${(file.size / (1024 * 1024)).toFixed(2)} MB`
                : 'JPG, JPEG, PNG, MP4, MOV, TIF/TIFF/GeoTIFF, GeoJSON'}
            </span>
            <input
              type="file"
              accept=".jpg,.jpeg,.png,.mp4,.mov,.avi,.tif,.tiff,.geotiff,.geojson,.json"
              onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
              className="hidden"
            />
          </label>

          {uploading && (
            <div className="space-y-1">
              <div className="flex justify-between text-[11px] font-mono text-cyan-300">
                <span>Uploading dataset...</span>
                <span>{progress}%</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-navy-800">
                <div
                  className="h-full bg-cyan-400 transition-all duration-150"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
              {error}
            </div>
          )}
          {successMsg && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={uploading || !file}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-50"
          >
            <UploadCloud className="h-4 w-4" />
            {uploading ? 'Uploading & Extracting Metadata...' : 'Upload & Register Media'}
          </button>
        </form>

        {/* Uploaded Files Registry */}
        <div className="min-w-0 space-y-3 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-white">
            Registered Files ({uploads.length})
          </h3>
          <div className="max-h-[540px] space-y-2.5 overflow-y-auto pr-1">
            {uploads.length === 0 ? (
              <p className="text-xs text-slate-400">No files registered yet.</p>
            ) : (
              uploads.map((u) => (
                <div
                  key={u.id}
                  className="rounded-lg border border-navy-700 bg-navy-950/75 p-3 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold text-slate-100">{u.filename}</span>
                    <OriginBadge origin={u.data_origin} />
                  </div>
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-slate-400">
                    <span>{u.media_category}</span>
                    <span>•</span>
                    <span>{(u.file_size_bytes / 1024).toFixed(0)} KB</span>
                    {u.image_width && u.image_height && (
                      <>
                        <span>•</span>
                        <span>
                          {u.image_width}×{u.image_height}
                        </span>
                      </>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px]">
                    {u.has_geospatial_metadata ? (
                      <span className="inline-flex items-center gap-1 text-emerald-300">
                        <MapPin className="h-3 w-3" />
                        Geo Metadata: {u.geospatial_format} (
                        {u.latitude?.toFixed(4)}, {u.longitude?.toFixed(4)})
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-amber-300">
                        <FileWarning className="h-3 w-3" />
                        No geospatial metadata (visual analysis only)
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

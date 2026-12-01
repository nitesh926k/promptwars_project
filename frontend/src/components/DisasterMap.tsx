import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { Layers, Search } from 'lucide-react'
import type {
  AffectedZoneRecord,
  DamageAssessmentRecord,
  DetectionRecord,
  FacilityRecord,
} from '../types'

interface DisasterMapProps {
  detections: DetectionRecord[]
  zones: AffectedZoneRecord[]
  damagePoints: DamageAssessmentRecord[]
  facilities: FacilityRecord[]
  heightClass?: string
  showControls?: boolean
  onCenterChange?: (lat: number, lon: number) => void
}

// Default map center: Chennai, Tamil Nadu, India (never overwrites actual detection coordinates)
export const CHENNAI_DEFAULT_CENTER: [number, number] = [13.0827, 80.2707]
export const CHENNAI_DEFAULT_ZOOM = 11

export function DisasterMap({
  detections,
  zones,
  damagePoints,
  facilities,
  heightClass = 'h-[320px] sm:h-[380px] lg:h-[440px]',
  showControls = true,
  onCenterChange,
}: DisasterMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const onCenterChangeRef = useRef(onCenterChange)
  onCenterChangeRef.current = onCenterChange
  const lastFitKeyRef = useRef<string>('')
  const isFittingRef = useRef<boolean>(false)
  const layerGroupsRef = useRef<{
    people: L.LayerGroup
    vehicles: L.LayerGroup
    zones: L.LayerGroup
    damage: L.LayerGroup
    hospitals: L.LayerGroup
    shelters: L.LayerGroup
  } | null>(null)

  const [visibility, setVisibility] = useState({
    people: true,
    vehicles: true,
    zones: true,
    damage: true,
    hospitals: true,
    shelters: true,
  })
  const [searchQuery, setSearchQuery] = useState('')
  const [searchStatus, setSearchStatus] = useState<string | null>(null)

  // Initialize Leaflet map once centered on Chennai (13.0827, 80.2707, zoom 11)
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const map = L.map(containerRef.current, {
      center: CHENNAI_DEFAULT_CENTER,
      zoom: CHENNAI_DEFAULT_ZOOM,
      zoomControl: true,
    })

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    const groups = {
      people: L.layerGroup().addTo(map),
      vehicles: L.layerGroup().addTo(map),
      zones: L.layerGroup().addTo(map),
      damage: L.layerGroup().addTo(map),
      hospitals: L.layerGroup().addTo(map),
      shelters: L.layerGroup().addTo(map),
    }

    map.on('moveend', () => {
      if (isFittingRef.current) {
        isFittingRef.current = false
        return
      }
      const c = map.getCenter()
      onCenterChangeRef.current?.(Number(c.lat.toFixed(5)), Number(c.lng.toFixed(5)))
    })

    mapRef.current = map
    layerGroupsRef.current = groups

    return () => {
      map.remove()
      mapRef.current = null
      layerGroupsRef.current = null
    }
  }, [])

  // Toggle visibility
  useEffect(() => {
    const map = mapRef.current
    const groups = layerGroupsRef.current
    if (!map || !groups) return
    ;(Object.keys(visibility) as Array<keyof typeof visibility>).forEach((key) => {
      const grp = groups[key]
      if (visibility[key]) {
        if (!map.hasLayer(grp)) grp.addTo(map)
      } else {
        if (map.hasLayer(grp)) map.removeLayer(grp)
      }
    })
  }, [visibility])

  // Render data markers & polygons (preserving actual detection coordinates)
  useEffect(() => {
    const map = mapRef.current
    const groups = layerGroupsRef.current
    if (!map || !groups) return

    Object.values(groups).forEach((g) => g.clearLayers())
    const boundsPoints: L.LatLngExpression[] = []

    // 1. Affected zones
    zones.forEach((z) => {
      try {
        const ring = z.geometry?.coordinates?.[0]
        if (!ring || ring.length < 3) return
        const latlngs: [number, number][] = ring.map(([lon, lat]) => [lat, lon])
        latlngs.forEach((p) => boundsPoints.push(p))
        const color =
          z.severity === 'critical' || z.severity === 'severe' ? '#f97316' : '#38bdf8'
        L.polygon(latlngs, {
          color,
          weight: 2,
          fillColor: color,
          fillOpacity: 0.22,
        })
          .bindPopup(
            `<div class="text-xs space-y-1">
              <div class="font-bold text-cyan-300">${z.name}</div>
              <div>Type: <span class="font-mono">${z.zone_type}</span> | Severity: <b>${z.severity}</b></div>
              <div>Confidence: ${z.confidence_level} | Origin: <span class="font-mono">${z.data_origin}</span></div>
              <div class="text-slate-300">${z.description}</div>
            </div>`
          )
          .addTo(groups.zones)
      } catch {
        // Ignore malformed geometry
      }
    })

    // 2. Detections (People vs Vehicles/Other)
    detections.forEach((d) => {
      if (d.latitude == null || d.longitude == null) return
      const pt: [number, number] = [d.latitude, d.longitude]
      boundsPoints.push(pt)
      const isPerson = d.object_class === 'person'
      const color = isPerson ? '#f43f5e' : '#f97316'
      const targetGroup = isPerson ? groups.people : groups.vehicles

      L.circleMarker(pt, {
        radius: isPerson ? 8 : 6,
        color: '#070d18',
        weight: 2,
        fillColor: color,
        fillOpacity: 0.9,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold uppercase text-cyan-300">${d.object_class} (${d.id})</div>
            <div>Source: <span class="font-mono">${d.source}</span> | Conf: ${
              d.confidence != null ? (d.confidence * 100).toFixed(0) + '%' : 'N/A (AI observation)'
            }</div>
            <div>Georef: <span class="font-mono">${d.georeferencing_method}</span></div>
            <div>Accuracy: ${d.location_accuracy_status}</div>
            <div>Origin: <span class="font-mono">${d.data_origin}</span></div>
            ${d.notes ? `<div class="text-slate-300">${d.notes}</div>` : ''}
          </div>`
        )
        .addTo(targetGroup)
    })

    // 3. Damage points
    damagePoints.forEach((dmg) => {
      if (dmg.latitude == null || dmg.longitude == null) return
      const pt: [number, number] = [dmg.latitude, dmg.longitude]
      boundsPoints.push(pt)
      L.circleMarker(pt, {
        radius: 7,
        color: '#f97316',
        weight: 2,
        fillColor: '#ea580c',
        fillOpacity: 0.65,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-orange-300">${dmg.category.replace('_', ' ').toUpperCase()}</div>
            <div>Severity: <b>${dmg.severity}</b> | Confidence: ${dmg.confidence_level}</div>
            <div class="text-slate-200">${dmg.assessment_summary}</div>
            <div class="text-amber-300">${dmg.uncertainty_note}</div>
          </div>`
        )
        .addTo(groups.damage)
    })

    // 4. Facilities (Hospitals / Shelters / Fire stations)
    facilities.forEach((f) => {
      const pt: [number, number] = [f.latitude, f.longitude]
      boundsPoints.push(pt)
      const isHospital = f.facility_type === 'hospital'
      const targetGroup = isHospital ? groups.hospitals : groups.shelters
      const color = isHospital ? '#10b981' : '#3b82f6'

      L.circleMarker(pt, {
        radius: 7,
        color: '#ffffff',
        weight: 1.5,
        fillColor: color,
        fillOpacity: 0.95,
      })
        .bindPopup(
          `<div class="text-xs space-y-1">
            <div class="font-bold text-emerald-300">${f.name}</div>
            <div>Type: <span class="font-mono">${f.facility_type}</span></div>
            ${f.address ? `<div>${f.address}</div>` : ''}
            ${f.distance_km != null ? `<div>Distance: <b>${f.distance_km} km</b></div>` : ''}
            <div class="text-slate-400">${f.capacity_note || f.source}</div>
          </div>`
        )
        .addTo(targetGroup)
    })

    const fitKey = [
      detections.map((d) => d.id).join(','),
      zones.map((z) => z.id).join(','),
      damagePoints.map((p) => p.id).join(','),
      facilities.map((f) => f.id).join(','),
    ].join('|')

    if (boundsPoints.length > 0 && fitKey !== lastFitKeyRef.current) {
      lastFitKeyRef.current = fitKey
      isFittingRef.current = true
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [36, 36], maxZoom: 15 })
    } else if (boundsPoints.length === 0 && lastFitKeyRef.current !== '') {
      // Return to Chennai default view when data is cleared
      lastFitKeyRef.current = ''
      isFittingRef.current = true
      map.setView(CHENNAI_DEFAULT_CENTER, CHENNAI_DEFAULT_ZOOM)
    }
  }, [detections, zones, damagePoints, facilities])

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!searchQuery.trim() || !mapRef.current) return

    const coordMatch = searchQuery.trim().match(/^(-?\d+(\.\d+)?)\s*,\s*(-?\d+(\.\d+)?)$/)
    if (coordMatch) {
      const lat = parseFloat(coordMatch[1])
      const lon = parseFloat(coordMatch[3])
      mapRef.current.setView([lat, lon], 13)
      setSearchStatus(`Centered on ${lat.toFixed(4)}, ${lon.toFixed(4)}`)
      return
    }

    setSearchStatus('Searching OpenStreetMap...')
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(
          searchQuery
        )}`
      )
      const data = await res.json()
      if (Array.isArray(data) && data.length > 0) {
        const lat = parseFloat(data[0].lat)
        const lon = parseFloat(data[0].lon)
        mapRef.current.setView([lat, lon], 13)
        setSearchStatus(data[0].display_name.split(',').slice(0, 2).join(','))
      } else {
        setSearchStatus('Location not found')
      }
    } catch {
      setSearchStatus('OSM search unavailable offline — enter lat, lon')
    }
  }

  return (
    <div className="space-y-2.5">
      {showControls && (
        <div className="flex flex-col gap-2.5 rounded-lg border border-navy-700 bg-navy-900/90 p-2.5 xl:flex-row xl:items-center xl:justify-between">
          <form onSubmit={handleSearch} className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
            <div className="relative min-w-[180px] flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search place or lat, lon (default: Chennai)"
                aria-label="Search map location or coordinates"
                className="min-h-[36px] w-full rounded-md border border-navy-700 bg-navy-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="min-h-[36px] rounded-md border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-500/25"
            >
              Locate
            </button>
            <button
              type="button"
              onClick={() => {
                mapRef.current?.setView(CHENNAI_DEFAULT_CENTER, CHENNAI_DEFAULT_ZOOM)
                setSearchStatus('Chennai (13.0827, 80.2707)')
              }}
              className="min-h-[36px] rounded-md border border-navy-700 bg-navy-950 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-500/40 hover:text-cyan-300"
            >
              Chennai
            </button>
            {searchStatus && <span className="text-[11px] text-slate-400">{searchStatus}</span>}
          </form>

          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <Layers className="mr-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
            {(
              [
                ['people', 'People', 'bg-rose-500'],
                ['vehicles', 'Vehicles', 'bg-orange-500'],
                ['zones', 'Flood Zones', 'bg-cyan-400'],
                ['damage', 'Damage', 'bg-orange-600'],
                ['hospitals', 'Hospitals', 'bg-emerald-500'],
                ['shelters', 'Shelters/Rescue', 'bg-blue-500'],
              ] as const
            ).map(([key, label, dot]) => (
              <button
                key={key}
                type="button"
                onClick={() => setVisibility((v) => ({ ...v, [key]: !v[key] }))}
                className={`inline-flex min-h-[32px] items-center gap-1.5 rounded border px-2 py-1 font-medium transition ${
                  visibility[key]
                    ? 'border-navy-600 bg-navy-800 text-slate-100'
                    : 'border-navy-800 bg-navy-950 text-slate-500'
                }`}
              >
                <span className={`h-2 w-2 rounded-full ${dot}`} />
                {label}
              </button>
            ))}
          </div>
        </div>
      )}

      <div
        ref={containerRef}
        className={`w-full overflow-hidden rounded-xl border border-navy-700/80 ${heightClass}`}
      />
    </div>
  )
}

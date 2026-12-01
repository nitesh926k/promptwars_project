import { useState } from 'react'
import {
  AlertTriangle,
  Building2,
  Download,
  FileSpreadsheet,
  MapPin,
  Route,
  ShieldAlert,
} from 'lucide-react'
import { api } from '../api/client'
import { OriginBadge, SeverityBadge } from '../components/StatusBadge'
import type { PriorityLevel, ResponseRecommendation } from '../types'

interface EmergencyResponsePlannerProps {
  selectedDisasterId: string
  plans: ResponseRecommendation[]
}

export function EmergencyResponsePlanner({
  selectedDisasterId,
  plans,
}: EmergencyResponsePlannerProps) {
  const [filter, setFilter] = useState<'all' | PriorityLevel>('all')

  const filtered = filter === 'all' ? plans : plans.filter((p) => p.priority === filter)
  const counts = {
    all: plans.length,
    high: plans.filter((p) => p.priority === 'high').length,
    medium: plans.filter((p) => p.priority === 'medium').length,
    low: plans.filter((p) => p.priority === 'low').length,
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white sm:text-lg">
            SENTINEL AI Emergency Response Planner
          </h2>
          <p className="text-xs text-slate-400">
            Explainable decision-support plans detailing what was detected, where, why it matters, recommended actions, and verification gaps. Human commander verification is mandatory.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={api.getCsvExportUrl(selectedDisasterId || undefined)}
            download
            className="inline-flex items-center gap-1.5 rounded-lg border border-navy-600 bg-navy-850 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-cyan-500/40 hover:text-cyan-300"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            Export CSV
          </a>
          <a
            href={api.getGeoJsonExportUrl(selectedDisasterId || undefined)}
            download
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/25"
          >
            <Download className="h-3.5 w-3.5" />
            Export GeoJSON
          </a>
        </div>
      </div>

      {/* Priority Filter Tabs */}
      <div className="flex flex-wrap gap-2">
        {(['all', 'high', 'medium', 'low'] as const).map((lvl) => (
          <button
            key={lvl}
            onClick={() => setFilter(lvl)}
            className={`rounded-lg border px-3.5 py-1.5 text-xs font-semibold uppercase transition ${
              filter === lvl
                ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-300'
                : 'border-navy-700 bg-navy-900 text-slate-400 hover:text-slate-200'
            }`}
          >
            {lvl} ({counts[lvl]})
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-navy-700 bg-navy-900/50 p-10 text-center text-xs text-slate-400">
          No response plans match this filter yet. Run the 5-Agent Coordination pipeline or Load Demo Scenario.
        </div>
      ) : (
        <div className="space-y-4">
          {filtered.map((plan) => (
            <div
              key={plan.id}
              className="rounded-xl border border-navy-700/80 bg-navy-900 p-5 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-navy-800 pb-3">
                <div className="flex items-center gap-2.5">
                  <ShieldAlert className="h-5 w-5 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">{plan.location_name}</h3>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge level={plan.priority} />
                  <OriginBadge origin={plan.data_origin} />
                  <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300">
                    Decision Support — Human Verification Required
                  </span>
                </div>
              </div>

              {/* 5 Explainability Questions */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5 text-xs">
                <div className="rounded-lg border border-navy-800 bg-navy-950/75 p-3">
                  <p className="mb-1 font-mono text-[10px] uppercase text-cyan-400">
                    1. What was detected?
                  </p>
                  <p className="text-slate-200">{plan.what_detected}</p>
                </div>
                <div className="rounded-lg border border-navy-800 bg-navy-950/75 p-3">
                  <p className="mb-1 font-mono text-[10px] uppercase text-cyan-400">
                    2. Where was it detected?
                  </p>
                  <p className="text-slate-200">{plan.where_detected}</p>
                </div>
                <div className="rounded-lg border border-navy-800 bg-navy-950/75 p-3">
                  <p className="mb-1 font-mono text-[10px] uppercase text-cyan-400">
                    3. Why is it important?
                  </p>
                  <p className="text-slate-200">{plan.why_important}</p>
                </div>
                <div className="rounded-lg border border-navy-800 bg-navy-950/75 p-3">
                  <p className="mb-1 font-mono text-[10px] uppercase text-cyan-400">
                    4. What action is recommended?
                  </p>
                  <p className="text-slate-100 font-medium">{plan.recommended_action}</p>
                </div>
                <div className="rounded-lg border border-navy-800 bg-navy-950/75 p-3">
                  <p className="mb-1 font-mono text-[10px] uppercase text-amber-300">
                    5. Additional info needed?
                  </p>
                  <p className="text-amber-100/90">{plan.additional_info_needed}</p>
                </div>
              </div>

              {/* Facilities, Route, Suggested Resources, Uncertainties */}
              <div className="grid gap-4 md:grid-cols-3 text-xs">
                <div className="rounded-lg border border-navy-800 bg-navy-950/60 p-3 space-y-1.5">
                  <div className="flex items-center gap-1.5 font-semibold text-emerald-300">
                    <Building2 className="h-3.5 w-3.5" />
                    Nearby Emergency Facilities
                  </div>
                  {plan.nearby_facilities.length === 0 ? (
                    <p className="text-slate-400">No nearby facilities indexed yet.</p>
                  ) : (
                    <ul className="space-y-1 text-slate-300">
                      {plan.nearby_facilities.map((f, idx) => (
                        <li key={idx} className="flex justify-between gap-2">
                          <span className="truncate">
                            <MapPin className="mr-1 inline h-3 w-3 text-emerald-400" />
                            {f.name}
                          </span>
                          <span className="font-mono text-slate-400">
                            {f.distance_km != null ? `${f.distance_km} km` : ''}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-lg border border-navy-800 bg-navy-950/60 p-3 space-y-1.5">
                  <div className="flex items-center gap-1.5 font-semibold text-blue-300">
                    <Route className="h-3.5 w-3.5" />
                    Route &amp; Accessibility Notes
                  </div>
                  <p className="text-slate-300">{plan.accessible_route_note}</p>
                </div>

                <div className="rounded-lg border border-navy-800 bg-navy-950/60 p-3 space-y-1.5">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-300">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Suggested Resources &amp; Uncertainties
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {plan.suggested_resources.map((r, i) => (
                      <span
                        key={i}
                        className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[11px] text-cyan-200"
                      >
                        {r}
                      </span>
                    ))}
                  </div>
                  <p className="text-[11px] text-slate-400">
                    {plan.uncertainty_flags.join(' • ')} (Resource availability is not fabricated; confirm locally.)
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

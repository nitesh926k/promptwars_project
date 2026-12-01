import { useState } from 'react'
import { AlertTriangle, Bot, CheckCircle2, Cpu, Loader2, Network } from 'lucide-react'
import { api } from '../api/client'
import { OriginBadge, SeverityBadge } from '../components/StatusBadge'
import type { AgentRunRecord, DisasterRecord } from '../types'

interface AgenticCoordinationProps {
  disasters: DisasterRecord[]
  selectedDisasterId: string
  agentRuns: AgentRunRecord[]
  onCoordinationComplete: () => Promise<void>
}

export function AgenticCoordination({
  disasters,
  selectedDisasterId,
  agentRuns,
  onCoordinationComplete,
}: AgenticCoordinationProps) {
  const [targetDisasterId, setTargetDisasterId] = useState(
    selectedDisasterId || disasters[0]?.id || ''
  )
  const [useGemini, setUseGemini] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const effectiveDisasterId = targetDisasterId || selectedDisasterId || disasters[0]?.id || ''

  const handleRunAgents = async () => {
    if (!effectiveDisasterId) {
      setError('Please select or load a disaster incident first.')
      return
    }
    setRunning(true)
    setError(null)
    try {
      await api.runAgents({
        disaster_id: effectiveDisasterId,
        include_gemini_reasoning: useGemini,
      })
      await onCoordinationComplete()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent coordination failed')
    } finally {
      setRunning(false)
    }
  }

  const latestRun =
    agentRuns.find((r) => !effectiveDisasterId || r.disaster_id === effectiveDisasterId) ||
    agentRuns[0] ||
    null

  const agentOrder = [
    ['detection_agent', 'Agent 1: Detection Agent'],
    ['damage_agent', 'Agent 2: Damage Assessment Agent'],
    ['spatial_agent', 'Agent 3: Spatial Intelligence Agent'],
    ['priority_agent', 'Agent 4: Priority Assessment Agent'],
    ['emergency_response_agent', 'Agent 5: Emergency Response Agent'],
  ] as const

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-navy-700/80 bg-navy-900 p-4 sm:p-5">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-white sm:text-lg">
            SENTINEL AI Multi-Agent Coordination
          </h2>
          <p className="text-xs text-slate-400">
            Coordinates 5 specialised SENTINEL AI agents + Main Coordinator using structured JSON &amp; Gemini reasoning, flagging inconsistencies without inventing missing evidence.
          </p>
        </div>
        <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
          <select
            value={effectiveDisasterId}
            onChange={(e) => setTargetDisasterId(e.target.value)}
            className="min-h-[38px] w-full rounded-lg border border-navy-700 bg-navy-950 px-3 py-2 text-xs text-slate-100 sm:w-auto"
          >
            {disasters.length === 0 ? (
              <option value="">No disasters available</option>
            ) : (
              disasters.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))
            )}
          </select>
          <label className="flex items-center gap-1.5 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={useGemini}
              onChange={(e) => setUseGemini(e.target.checked)}
              className="rounded border-navy-600 bg-navy-950"
            />
            Gemini Reasoning
          </label>
          <button
            onClick={handleRunAgents}
            disabled={running || !effectiveDisasterId}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
            {running ? 'Coordinating Agents...' : 'Run 5-Agent Coordination'}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
          {error}
        </div>
      )}

      {!latestRun ? (
        <div className="rounded-xl border border-dashed border-navy-700 bg-navy-900/50 p-10 text-center text-xs text-slate-400">
          No agent coordination run recorded yet. Click <b>Run 5-Agent Coordination</b> or load the Demo Scenario.
        </div>
      ) : (
        <div className="space-y-6">
          {/* Coordinator Unified Report */}
          <div className="rounded-xl border border-cyan-500/35 bg-navy-900 p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Cpu className="h-5 w-5 text-cyan-400" />
                <h3 className="text-base font-semibold text-white">
                  Main Coordinator Unified Assessment
                </h3>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {latestRun.coordinator_summary.overall_severity && (
                  <SeverityBadge level={latestRun.coordinator_summary.overall_severity} />
                )}
                <OriginBadge origin={latestRun.data_origin} />
                <span className="rounded border border-navy-600 bg-navy-950 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                  {latestRun.used_gemini ? `Gemini: ${latestRun.model_name}` : latestRun.model_name}
                </span>
              </div>
            </div>

            <p className="text-sm font-medium text-cyan-200">
              {latestRun.coordinator_summary.headline}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {latestRun.coordinator_summary.data_origin_notice}
            </p>

            {(latestRun.coordinator_summary.key_findings || []).length > 0 && (
              <ul className="mt-3 space-y-1.5 text-xs text-slate-200">
                {latestRun.coordinator_summary.key_findings?.map((f, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            )}

            {latestRun.inconsistencies_flagged.length > 0 && (
              <div className="mt-4 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-amber-300">
                  <AlertTriangle className="h-4 w-4" />
                  Coordinator Inconsistency &amp; Verification Flags
                </div>
                <ul className="list-disc space-y-1 pl-5 text-xs text-amber-200/90">
                  {latestRun.inconsistencies_flagged.map((flag, i) => (
                    <li key={i}>{flag}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Individual Agent Cards */}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {agentOrder.map(([key, title]) => {
              const data = latestRun.agent_outputs?.[key] || {}
              return (
                <div
                  key={key}
                  className="rounded-xl border border-navy-700/80 bg-navy-900 p-4 space-y-2.5"
                >
                  <div className="flex items-center gap-2 border-b border-navy-800 pb-2">
                    <Bot className="h-4 w-4 text-cyan-400" />
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-cyan-300">
                      {title}
                    </h4>
                  </div>
                  <div className="space-y-1.5 text-xs text-slate-300">
                    {Object.entries(data).map(([k, v]) => {
                      if (k === 'agent') return null
                      return (
                        <div key={k} className="rounded bg-navy-950/70 px-2.5 py-1.5">
                          <span className="font-mono text-[10px] uppercase text-slate-400">
                            {k.replace(/_/g, ' ')}:{' '}
                          </span>
                          <span className="text-slate-200">
                            {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

import type { DataOrigin } from '../types'

export function OriginBadge({ origin }: { origin: DataOrigin }) {
  if (origin === 'simulated_demo') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-amber-300">
        SIMULATED DEMO
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-cyan-300">
      UPLOADED DATA
    </span>
  )
}

export function SeverityBadge({ level }: { level: string }) {
  const norm = level.toLowerCase()
  const styles: Record<string, string> = {
    critical: 'border-red-500/50 bg-red-500/15 text-red-300',
    high: 'border-red-500/50 bg-red-500/15 text-red-300',
    severe: 'border-orange-500/50 bg-orange-500/15 text-orange-300',
    medium: 'border-amber-500/50 bg-amber-500/15 text-amber-300',
    moderate: 'border-amber-500/50 bg-amber-500/15 text-amber-300',
    low: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
    minor: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
    unknown: 'border-slate-600 bg-slate-800 text-slate-300',
    uncertain: 'border-slate-600 bg-slate-800 text-slate-300',
  }
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${
        styles[norm] || styles.unknown
      }`}
    >
      {level}
    </span>
  )
}

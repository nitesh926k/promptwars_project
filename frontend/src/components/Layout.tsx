import { useEffect, useState } from 'react'
import {
  Activity,
  Bot,
  Cpu,
  Database,
  Download,
  FileSpreadsheet,
  LayoutDashboard,
  Map as MapIcon,
  Menu,
  ShieldAlert,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import sentinelLogo from '../assets/sentinel-logo.jpg'
import { api } from '../api/client'
import type { DisasterRecord, HealthResponse } from '../types'

export type NavTab = 'overview' | 'upload' | 'analysis' | 'map' | 'agents' | 'response'

interface LayoutProps {
  activeTab: NavTab
  onTabChange: (tab: NavTab) => void
  health: HealthResponse | null
  disasters: DisasterRecord[]
  selectedDisasterId: string
  onSelectDisaster: (id: string) => void
  onLoadDemo: () => Promise<void>
  onClearDemo: () => Promise<void>
  busyDemo: boolean
  children: React.ReactNode
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'overview', label: 'Overview Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Data Upload Centre', icon: UploadCloud },
  { id: 'analysis', label: 'SENTINEL AI Analysis', icon: Cpu },
  { id: 'map', label: 'Geospatial & Georef', icon: MapIcon },
  { id: 'agents', label: 'SENTINEL AI Agents', icon: Bot },
  { id: 'response', label: 'Response Planner', icon: ShieldAlert },
]

export function Layout({
  activeTab,
  onTabChange,
  health,
  disasters,
  selectedDisasterId,
  onSelectDisaster,
  onLoadDemo,
  onClearDemo,
  busyDemo,
  children,
}: LayoutProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const hasDemoLoaded = disasters.some((d) => d.data_origin === 'simulated_demo')

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileMenuOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  const handleNavClick = (tab: NavTab) => {
    onTabChange(tab)
    setMobileMenuOpen(false)
  }

  const sidebarContent = (
    <>
      <div className="flex items-center justify-between border-b border-navy-700/70 px-4 py-4">
        <div className="flex items-center gap-3 min-w-0">
          <img
            src={sentinelLogo}
            alt="SENTINEL official logo"
            className="h-10 w-10 shrink-0 rounded-lg border border-cyan-500/35 bg-black object-contain"
          />
          <div className="min-w-0">
            <h1 className="truncate text-sm font-bold tracking-wider text-white">SENTINEL</h1>
            <p className="truncate text-[11px] font-medium text-cyan-400">Disaster Intelligence</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileMenuOpen(false)}
          aria-label="Close navigation menu"
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-navy-700 text-slate-300 hover:text-white lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav aria-label="Main navigation" className="flex-1 space-y-1 overflow-y-auto p-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const active = activeTab === item.id
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleNavClick(item.id)}
              className={`flex min-h-[44px] w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                active
                  ? 'border border-cyan-500/40 bg-cyan-500/12 text-cyan-300'
                  : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              }`}
            >
              <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-cyan-400' : 'text-slate-400'}`} />
              <span className="truncate">{item.label}</span>
            </button>
          )
        })}
      </nav>

      {/* System Status & Exports */}
      <div className="space-y-3 border-t border-navy-700/70 p-4">
        <div className="rounded-lg border border-navy-700 bg-navy-950/75 p-3 text-xs">
          <div className="mb-2 flex items-center justify-between">
            <span className="font-semibold text-slate-200">SENTINEL AI Engine</span>
            <span
              className={`inline-flex items-center gap-1 font-mono text-[11px] ${
                health?.status === 'ok' ? 'text-emerald-400' : 'text-orange-400'
              }`}
            >
              <Activity className="h-3 w-3" />
              {health?.status === 'ok' ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>
          <div className="space-y-1 font-mono text-[11px] text-slate-400">
            <div className="flex justify-between gap-2">
              <span>Gemini:</span>
              <span className={health?.gemini_configured ? 'text-cyan-300 truncate' : 'text-orange-300'}>
                {health?.gemini_configured ? health.gemini_model : 'Not set'}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span>Vision CV:</span>
              <span className="truncate text-slate-200">{health?.yolo_mode || '—'}</span>
            </div>
          </div>
        </div>

        <div className="space-y-1.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Export Reports
          </p>
          <div className="grid grid-cols-2 gap-2">
            <a
              href={api.getCsvExportUrl(selectedDisasterId || undefined)}
              download
              className="flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-navy-700 bg-navy-850 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition hover:border-cyan-500/40 hover:text-cyan-300"
            >
              <FileSpreadsheet className="h-3.5 w-3.5" />
              CSV
            </a>
            <a
              href={api.getGeoJsonExportUrl(selectedDisasterId || undefined)}
              download
              className="flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-navy-700 bg-navy-850 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition hover:border-cyan-500/40 hover:text-cyan-300"
            >
              <Download className="h-3.5 w-3.5" />
              GeoJSON
            </a>
          </div>
        </div>
      </div>
    </>
  )

  return (
    <div className="flex min-h-screen w-full overflow-x-hidden bg-[#070d18] text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-navy-700/70 bg-navy-900 lg:flex">
        {sidebarContent}
      </aside>

      {/* Mobile / Tablet Slide-Over Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-[1100] flex lg:hidden">
          <div
            className="fixed inset-0 z-[1100] bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-[1200] flex w-72 max-w-[85vw] flex-col border-r border-navy-700 bg-navy-900 shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Command Header */}
        <header className="sticky top-0 z-[1050] flex flex-col gap-2.5 border-b border-navy-700/70 bg-navy-900/95 px-3 py-2.5 backdrop-blur sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:px-4 lg:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileMenuOpen}
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-navy-700 bg-navy-950 text-slate-200 hover:border-cyan-500/50 hover:text-cyan-300 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2 lg:hidden">
              <img
                src={sentinelLogo}
                alt="SENTINEL logo"
                className="h-8 w-8 shrink-0 rounded-md border border-cyan-500/35 bg-black object-contain"
              />
              <span className="text-xs font-bold tracking-wider text-white sm:text-sm">SENTINEL</span>
            </div>

            <div className="flex min-w-0 flex-1 items-center gap-2">
              <Database className="hidden h-4 w-4 shrink-0 text-cyan-400 sm:block" />
              <label
                htmlFor="disaster-scope"
                className="hidden shrink-0 text-xs font-medium text-slate-400 md:inline"
              >
                Active Incident:
              </label>
              <select
                id="disaster-scope"
                value={selectedDisasterId}
                onChange={(e) => onSelectDisaster(e.target.value)}
                className="min-h-[38px] w-full min-w-0 max-w-full rounded-md border border-navy-700 bg-navy-950 px-2.5 py-1.5 text-xs font-medium text-slate-100 focus:border-cyan-500 focus:outline-none sm:max-w-[290px]"
              >
                <option value="">All Incidents (Combined View)</option>
                {disasters.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.data_origin === 'simulated_demo' ? '[DEMO] ' : '[LIVE] '}
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onLoadDemo}
              disabled={busyDemo}
              className="inline-flex min-h-[38px] flex-1 items-center justify-center gap-1.5 rounded-md border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-semibold text-cyan-300 transition hover:bg-cyan-500/25 disabled:opacity-50 sm:flex-none"
            >
              <Sparkles className="h-3.5 w-3.5 shrink-0" />
              <span>{busyDemo ? 'Loading...' : hasDemoLoaded ? 'Reload Demo' : 'Load Demo Scenario'}</span>
            </button>
            {hasDemoLoaded && (
              <button
                type="button"
                onClick={onClearDemo}
                disabled={busyDemo}
                className="inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-md border border-orange-500/40 bg-orange-500/10 px-2.5 py-1.5 text-xs font-medium text-orange-300 transition hover:bg-orange-500/20 disabled:opacity-50"
              >
                <Trash2 className="h-3.5 w-3.5 shrink-0" />
                <span>Clear Demo</span>
              </button>
            )}
          </div>
        </header>

        <main className="min-w-0 flex-1 p-3 sm:p-4 lg:p-6">{children}</main>
      </div>
    </div>
  )
}

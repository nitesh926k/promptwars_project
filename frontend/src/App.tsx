import { useCallback, useEffect, useMemo, useState } from 'react'
import sentinelLogo from './assets/sentinel-logo.jpg'
import { api } from './api/client'
import { Layout, type NavTab } from './components/Layout'
import { AIAnalysisCentre } from './pages/AIAnalysisCentre'
import { AgenticCoordination } from './pages/AgenticCoordination'
import { DataUploadCentre } from './pages/DataUploadCentre'
import { EmergencyResponsePlanner } from './pages/EmergencyResponsePlanner'
import { GeospatialIntelligence } from './pages/GeospatialIntelligence'
import { OverviewDashboard } from './pages/OverviewDashboard'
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
} from './types'

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('overview')
  const [selectedDisasterId, setSelectedDisasterId] = useState('')
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [overview, setOverview] = useState<OverviewResponse | null>(null)
  const [disasters, setDisasters] = useState<DisasterRecord[]>([])
  const [uploads, setUploads] = useState<UploadedFileRecord[]>([])
  const [detections, setDetections] = useState<DetectionRecord[]>([])
  const [assessments, setAssessments] = useState<DamageAssessmentRecord[]>([])
  const [zones, setZones] = useState<AffectedZoneRecord[]>([])
  const [facilities, setFacilities] = useState<FacilityRecord[]>([])
  const [agentRuns, setAgentRuns] = useState<AgentRunRecord[]>([])
  const [plans, setPlans] = useState<ResponseRecommendation[]>([])
  const [loading, setLoading] = useState(true)
  const [busyDemo, setBusyDemo] = useState(false)
  const [globalError, setGlobalError] = useState<string | null>(null)

  const refreshAll = useCallback(
    async (scopeId?: string) => {
      const targetId = scopeId !== undefined ? scopeId : selectedDisasterId
      const dParam = targetId || undefined
      try {
        setGlobalError(null)
        // Warm/verify backend first so Render cold starts do not trip concurrent requests
        const h = await api.health()
        setHealth(h)
        const [ov, dis, upl, loc, allDets, dmg, fac, runs, rPlans] = await Promise.all([
          api.overview(dParam),
          api.listDisasters(),
          api.listUploads(dParam),
          api.listLocations(dParam),
          api.listDetections(dParam),
          api.listDamageAssessments(dParam),
          api.listFacilities({ disasterId: dParam }),
          api.listAgentRuns(dParam),
          api.listResponsePlans(dParam),
        ])
        setOverview(ov)
        setDisasters(dis)
        setUploads(upl)
        setZones(loc.affected_zones)
        setDetections(allDets)
        setAssessments(dmg)
        setFacilities(fac.facilities)
        setAgentRuns(runs)
        setPlans(rPlans)
      } catch (err) {
        setGlobalError(
          err instanceof Error
            ? `Backend connection error: ${err.message}`
            : 'Unable to reach backend API'
        )
      } finally {
        setLoading(false)
      }
    },
    [selectedDisasterId]
  )

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  const handleLoadDemo = async () => {
    setBusyDemo(true)
    try {
      await api.loadDemo()
      setSelectedDisasterId('')
      await refreshAll('')
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : 'Failed to load demo scenario')
    } finally {
      setBusyDemo(false)
    }
  }

  const handleClearDemo = async () => {
    setBusyDemo(true)
    try {
      await api.clearDemo()
      if (selectedDisasterId.startsWith('demo-')) {
        setSelectedDisasterId('')
        await refreshAll('')
      } else {
        await refreshAll()
      }
    } finally {
      setBusyDemo(false)
    }
  }

  const handleSelectDisaster = async (id: string) => {
    setSelectedDisasterId(id)
    await refreshAll(id)
  }

  const handleUploaded = async (newDisasterId: string) => {
    setSelectedDisasterId(newDisasterId)
    await refreshAll(newDisasterId)
  }

  const georefDetections = useMemo(
    () => detections.filter((d) => d.latitude != null && d.longitude != null),
    [detections]
  )
  const georefDamagePoints = useMemo(
    () => assessments.filter((a) => a.latitude != null && a.longitude != null),
    [assessments]
  )

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      health={health}
      disasters={disasters}
      selectedDisasterId={selectedDisasterId}
      onSelectDisaster={handleSelectDisaster}
      onLoadDemo={handleLoadDemo}
      onClearDemo={handleClearDemo}
      busyDemo={busyDemo}
    >
      {globalError && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-orange-500/40 bg-orange-500/10 px-4 py-3 text-xs text-orange-200">
          <span className="min-w-0 flex-1 break-words">{globalError}</span>
          <button
            type="button"
            onClick={() => refreshAll()}
            className="shrink-0 rounded-md border border-orange-400/50 bg-orange-500/20 px-3 py-1.5 font-semibold text-orange-100 hover:bg-orange-500/30"
          >
            Retry Connection
          </button>
        </div>
      )}

      {loading && !overview ? (
        <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
          <img
            src={sentinelLogo}
            alt="SENTINEL logo"
            className="h-16 w-16 animate-pulse rounded-xl border border-cyan-500/40 bg-black object-contain p-1"
          />
          <div>
            <p className="text-sm font-bold tracking-wider text-white">SENTINEL</p>
            <p className="mt-1 text-xs text-cyan-300">
              Initialising SENTINEL AI Disaster Intelligence...
            </p>
          </div>
        </div>
      ) : (
        <>
          {activeTab === 'overview' && (
        <OverviewDashboard
          overview={overview}
          detections={georefDetections}
          zones={zones}
          damagePoints={georefDamagePoints}
          facilities={facilities}
          loading={loading}
          onNavigate={setActiveTab}
          onLoadDemo={handleLoadDemo}
        />
      )}

      {activeTab === 'upload' && (
        <DataUploadCentre
          disasters={disasters}
          uploads={uploads}
          selectedDisasterId={selectedDisasterId}
          onUploaded={handleUploaded}
        />
      )}

      {activeTab === 'analysis' && (
        <AIAnalysisCentre
          uploads={uploads}
          detections={detections}
          assessments={assessments}
          onAnalysisComplete={() => refreshAll()}
        />
      )}

      {activeTab === 'map' && (
        <GeospatialIntelligence
          selectedDisasterId={selectedDisasterId}
          detections={detections}
          zones={zones}
          damagePoints={georefDamagePoints}
          facilities={facilities}
          onRefresh={() => refreshAll()}
        />
      )}

      {activeTab === 'agents' && (
        <AgenticCoordination
          disasters={disasters}
          selectedDisasterId={selectedDisasterId}
          agentRuns={agentRuns}
          onCoordinationComplete={() => refreshAll()}
        />
      )}

      {activeTab === 'response' && (
        <EmergencyResponsePlanner
          selectedDisasterId={selectedDisasterId}
          plans={plans}
        />
      )}
        </>
      )}
    </Layout>
  )
}

export default App

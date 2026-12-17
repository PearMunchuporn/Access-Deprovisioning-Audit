import { useEffect, useState } from 'react'
import MainLayout from './components/layout/MainLayout'
import Dashboard from './pages/Dashboard'
import UploadFiles from './pages/UploadFiles'
import EmployeeAudit from './pages/EmployeeAudit'
import AccountDeprovisioning from './pages/AccountDeprovisioning'
import EvidenceFindings from './pages/EvidenceFindings'
import Reports from './pages/Reports'
import AuditHistory from './pages/AuditHistory'
import EngagementResult from './pages/EngagementResult'
import CompanyPolicyPage from './pages/CompanyPolicy'
import { getMe, getEngagements, getSavedResult } from './services/auditApi'
import type { PageKey, AuditResult, Auditor, Engagement, DrillFilter  } from './types/audit'

const SELECTED_ENGAGEMENT_KEY = 'selectedEngagementId'

function readSelectedEngagement() {
  try {
    return localStorage.getItem(SELECTED_ENGAGEMENT_KEY)
  } catch {
    return null
  }
}

function saveSelectedEngagement(engagementId: string) {
  try {
    localStorage.setItem(SELECTED_ENGAGEMENT_KEY, engagementId)
  } catch {
    // The remembered engagement is only a convenience.
  }
}

function errorText(error: unknown, fallback: string) {
  if (error instanceof Error) {
    try {
      const parsed = JSON.parse(error.message)
      return parsed.detail?.message ?? parsed.detail ?? fallback
    } catch {
      return error.message || fallback
    }
  }
  return fallback
}

export default function App() {
  const [activePage, setActivePage] = useState<PageKey>('dashboard')
  const [drill, setDrill] = useState<DrillFilter | null>(null)

  // Dashboard click -> open a page showing only the matching rows.
  function drillTo(page: PageKey, filter: DrillFilter) {
    setDrill(filter)
    setActivePage(page)
  }

  function navigate(page: PageKey) {
    setDrill(null)
    setActivePage(page)
  }
  const [auditResult, setAuditResult] = useState<AuditResult | null>(null)
  const [auditor, setAuditor] = useState<Auditor | null>(null)
  const [engagements, setEngagements] = useState<Engagement[]>([])
  const [selectedEngagementId, setSelectedEngagementId] = useState('')
  const [loadError, setLoadError] = useState('')
  const [ready, setReady] = useState(false)

  // Who is using the site, and which engagements they belong to.
  useEffect(() => {
    async function load() {
      try {
        const me = await getMe()
        const list = await getEngagements()
        setAuditor(me)
        setEngagements(list)

        const remembered = readSelectedEngagement()
        const start = list.find((e: Engagement) => e.EngagementID === remembered) ?? list[0]
        setSelectedEngagementId(start ? start.EngagementID : '')
      } catch (error) {
        setLoadError(errorText(error, 'Cannot open the audit site.'))
      } finally {
        setReady(true)
      }
    }
    load()
  }, [])


  useEffect(() => {
    setAuditResult(null)
    if (!selectedEngagementId) return

    let cancelled = false
    getSavedResult(selectedEngagementId)
      .then(data => { if (!cancelled) setAuditResult(data.result) })
      .catch(() => {})

    return () => { cancelled = true }
  }, [selectedEngagementId])

  function selectEngagement(engagementId: string) {
    setSelectedEngagementId(engagementId)
    saveSelectedEngagement(engagementId)
  }

  function viewEngagement(engagementId: string) {
    selectEngagement(engagementId)
    setActivePage('dashboard')
  }

  if (!ready) return null

  if (loadError) {
    return (
      <div className="page-content">
        <div className="notice notice-error">{loadError}</div>
      </div>
    )
  }

  const pages = {
    dashboard: <Dashboard auditResult={auditResult} onDrill={drillTo} />,
    upload: <UploadFiles onAuditComplete={setAuditResult} onEngagementDetected={selectEngagement} />,
    employees: <EmployeeAudit auditResult={auditResult} filter={drill} onClearFilter={() => setDrill(null)} />,
    deprovisioning: <AccountDeprovisioning auditResult={auditResult} filter={drill} onClearFilter={() => setDrill(null)} />,
    evidence: <EvidenceFindings auditResult={auditResult} />,
    reports: (
      <Reports
        auditResult={auditResult}
        engagement={engagements.find(e => e.EngagementID === selectedEngagementId) ?? null}
      />
    ),
    history: <AuditHistory />,
    engagements: <EngagementResult engagements={engagements} onView={viewEngagement} />,
    policy: <CompanyPolicyPage engagementId={selectedEngagementId} />,
  }

  return (
    <MainLayout
      activePage={activePage}
      onNavigate={navigate}
      auditor={auditor}
      engagements={engagements}
      selectedEngagementId={selectedEngagementId}
      onSelectEngagement={selectEngagement}
    >
      {pages[activePage]}
    </MainLayout>
  )
}
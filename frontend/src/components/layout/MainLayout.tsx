import { useState, type ReactNode } from 'react'
import { Bell, CircleHelp } from 'lucide-react'
import Sidebar from './Sidebar'
import type { PageKey, Auditor, Engagement } from '../../types/audit'

const titles: Record<PageKey, string> = {
  dashboard: 'Dashboard',
  upload: 'Upload Files',
  employees: 'Employee Audit',
  deprovisioning: 'Account Deprovisioning',
  evidence: 'Evidence & Findings',
  reports: 'Reports',
  history: 'Audit History',
  engagements: 'Engagement Result',
  policy: 'Company Policy',
}

function EngagementPicker({
  engagements, selectedEngagementId, onSelectEngagement,
}: {
  engagements: Engagement[]
  selectedEngagementId: string
  onSelectEngagement: (engagementId: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')

  const label = (engagement: Engagement) => `${engagement.EngagementID} - ${engagement.EngagementName}`
  const selected = engagements.find(engagement => engagement.EngagementID === selectedEngagementId)
  const query = search.trim().toLowerCase()
  const matches = engagements.filter(engagement => label(engagement).toLowerCase().includes(query))

  function choose(engagementId: string) {
    onSelectEngagement(engagementId)
    setSearch('')
    setOpen(false)
  }

  if (engagements.length === 0) {
    return <input className="engagement-select" value="No engagement" disabled aria-label="Engagement" readOnly />
  }

  return (
    <div className="engagement-picker">
      <input
        className="engagement-select"
        value={open ? search : selected ? label(selected) : ''}
        placeholder={selected ? label(selected) : 'Search engagement'}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onChange={event => setSearch(event.target.value)}
        onKeyDown={event => {
          if (event.key === 'Enter' && matches[0]) choose(matches[0].EngagementID)
          if (event.key === 'Escape') event.currentTarget.blur()
        }}
        aria-label="Engagement"
      />
      {open && (
        <div className="engagement-options" role="listbox">
          {matches.length === 0 && <div className="engagement-option empty">No matching engagement</div>}
          {matches.map(engagement => (
            <div
              key={engagement.EngagementID}
              role="option"
              aria-selected={engagement.EngagementID === selectedEngagementId}
              className={`engagement-option ${engagement.EngagementID === selectedEngagementId ? 'selected' : ''}`}
            
              onMouseDown={event => {
                event.preventDefault()
                choose(engagement.EngagementID)
              }}
            >
              {label(engagement)}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MainLayout({
  activePage, onNavigate, children,
  auditor, engagements, selectedEngagementId, onSelectEngagement,
}: {
  activePage: PageKey
  onNavigate: (page: PageKey) => void
  children: ReactNode
  auditor: Auditor | null
  engagements: Engagement[]
  selectedEngagementId: string
  onSelectEngagement: (engagementId: string) => void
}) {
  return (
    <div className="app-shell">
      <Sidebar activePage={activePage} onNavigate={onNavigate} />
      <main className="main-area">
        <header className="topbar">
          <div><div className="eyebrow">AI-ASSISTED IT General Controls (ITGC)</div><h1>{titles[activePage]}</h1></div>

          <div className="topbar-right">
            {activePage !== 'upload' && (
              <EngagementPicker
                engagements={engagements}
                selectedEngagementId={selectedEngagementId}
                onSelectEngagement={onSelectEngagement}
              />
            )}
            <div className="auditor-name">{auditor?.AuditorName ?? ''}</div>
          </div>
        </header>
        <div className="page-content">{children}</div>
      </main>
    </div>
  )
}
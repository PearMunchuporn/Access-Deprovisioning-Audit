import { useState } from 'react'
import { AlertTriangle, ChevronDown, ChevronRight, Flag, Search, User } from 'lucide-react'
import StatusBadge from '../components/common/StatusBadge'
import type { AuditPageProps, AuditRow, TicketNote } from '../types/audit'
import { displayStatus } from '../types/audit'

const FILE_LABELS: [string, string][] = [
  ['Staff Termination Register', 'file-register'],
  ['Termination Register', 'file-register'],
  ['IT Tickets', 'file-ticket'],
  ['IT Ticket', 'file-ticket'],
  ['Ticket', 'file-ticket'],
  ['IAM Event', 'file-iam'],
  ['Inventory', 'file-inventory'],
]

const FILE_LABEL_PATTERN = new RegExp(
  `(${FILE_LABELS.map(([label]) => label).join('|')}):`,
  'g'
)

function withFileBadges(value: unknown) {
  const text = String(value ?? '-')
  const parts: (string | JSX.Element)[] = []
  let last = 0

  for (const match of text.matchAll(FILE_LABEL_PATTERN)) {
    const label = match[1]
    const badgeClass = FILE_LABELS.find(([name]) => name === label)?.[1] ?? ''
    parts.push(text.slice(last, match.index))
    parts.push(
      <span key={match.index} className={`file-badge ${badgeClass}`}>{label}</span>
    )
    last = (match.index ?? 0) + match[0].length
  }

  parts.push(text.slice(last))
  return parts
}


const FINDING_TOPICS: [string, string][] = [
  ['No Ticket for Terminated Employee', 'HR ↔ Ticket'],
  ['Ticket Linked to Wrong HR Record ID', 'Ticket ↔ HR'],
  ['Employee Name from HR Differs from IT Ticket File', 'Ticket ↔ HR'],
  ['IAM Event Without Ticket', 'IAM ↔ Ticket'],
  ['IAM Event Refers to Missing Ticket', 'IAM ↔ Ticket'],
  ["IAM Event Uses Another Employee's Ticket", 'IAM ↔ Ticket'],
  ['Ticket Closed Before Disable', 'Ticket ↔ IAM'],
  ['Ticket Note Says Disabled, but No Disable in IAM Event for the System', 'Note ↔ IAM'],
  ['Ticket Note Completion Not Confirmed', 'Note'],
  ['Ticket Note Requires Verification', 'Note'],
  ['Ticket Note Insufficient Detail', 'Note'],
  ['Ticket Interpretation Invalid', 'Note'],
  ['Inventory Disabled Before IAM Disable', 'Inventory ↔ IAM'],
  ['Inventory Disabled Without Successful IAM Disable', 'Inventory ↔ IAM'],
  ['IAM Disabled but Inventory Active', 'IAM ↔ Inventory'],
  ['Granted System Not Found In Inventory', 'IAM/Note ↔ Inventory'],
  ['Email System Not Found In Inventory', 'Inventory'],
  ['HR Notification Late', 'HR ↔ Policy'],
  ['HR Submission Time Not Found', 'HR'],
  ['Ticket Opened Late', 'Ticket ↔ HR'],
  ['Time of Opening Ticket Not Found', 'Ticket'],
  ['Employee Not Found Termination Register', 'Ticket/IAM ↔ HR'],
  ['Late Disable Approval Not Valid', 'Approval'],
  ['Late Disable Approved But Disabled On Time', 'Approval ↔ IAM'],
  ['Password Not Reset Before Deadline', 'Approval ↔ IAM'],
  ['Self Deprovisioning', 'Segregation of duties'],
  ['Ticket Note Spelling Incorrect', 'Note'],
  ['Physical Access Not Found', 'Policy ↔ Inventory'],
  ['Record Without ID', 'Data quality'],        
  ['Blank or Invalid Value', 'Data quality'],           
  ['Last Working Day After Termination Date', 'Data quality'],
  ['Invalid Date or Time', 'Data quality'],
  ['Duplicate Record', 'Data quality'],         
]

const FIRST_SHOWN = 3

const EARLY_FLAG = 'Disabled Before Last Working Day'

function shortTime(value: unknown) {
  const text = String(value ?? '').trim()
  if (!text || text === 'null' || text === 'NaN' || text === 'NaT') return ''
  return text.replace('T', ' ').slice(0, 16)
}

function earlyDisableText(row: AuditRow) {
  const lastDay = String(row.last_working_day ?? '')
  const iam = shortTime(row.disabled_at)
  const snapshot = shortTime(row.snapshot_at)
  const inventoryEarly = String(row.inventory_status) === 'Disabled' && snapshot !== '' && snapshot.slice(0, 10) < lastDay
  const iamEarly = iam !== '' && iam.slice(0, 10) < lastDay
  if (inventoryEarly && (!iamEarly || snapshot < iam)) return `${snapshot} · Inventory snapshot`
  if (iamEarly) return `${iam} · IAM`
  return '—'
}

type EvidenceCell = { text: string; tone: string }
type EvidenceView = {
  headers: string[]
  rows: { label: string; cells: EvidenceCell[] }[]
  check: string
}

function evidenceViewOf(row: AuditRow): EvidenceView | null {
  try {
    return row.evidence_view ? (JSON.parse(String(row.evidence_view)) as EvidenceView) : null
  } catch {
    return null
  }
}

export default function EvidenceFindings({ auditResult }: AuditPageProps) {

  const findings = auditResult?.finding_explanations ?? auditResult?.evidence_consistency ?? []
  const relatedEvents = auditResult?.related_iam_events ?? {}
  const ticketNotes = auditResult?.ticket_notes ?? {}

  const [search, setSearch] = useState('')
  const [topicFilter, setTopicFilter] = useState('')
  const [closedTopics, setClosedTopics] = useState<Set<string>>(new Set())
  const [expandedTopics, setExpandedTopics] = useState<Set<string>>(new Set())
  const [openDetails, setOpenDetails] = useState<Set<number>>(new Set())


  const statusByEmployee = new Map(
    (auditResult?.final_summary ?? []).map(row => [String(row.employee_id), row.overall_status])
  )


  const ticketIdOf = (row: AuditRow) =>
    /Ticket: ([^|]+)/.exec(String(row.evidence_reference ?? ''))?.[1]?.trim() ?? ''

  const isTicketNoteFinding = (row: AuditRow) => String(row.issue ?? '').startsWith('Ticket Note')

  const firstFindingOfTicket = new Map<string, number>()
  findings.forEach((row, index) => {
    const ticketId = ticketIdOf(row)
    if (isTicketNoteFinding(row) && !firstFindingOfTicket.has(ticketId)) {
      firstFindingOfTicket.set(ticketId, index)
    }
  })


  const searchText = (row: AuditRow) => {
    const view = evidenceViewOf(row)
    const cells = view
      ? view.rows.flatMap(r => [r.label, ...r.cells.map(c => c.text)]).join(' ') + ' ' + view.check
      : `${row.details ?? ''} ${row.evidence_reference ?? ''}`
    return `${row.employee_name ?? ''} ${row.employee_id ?? ''} ${row.issue ?? ''} ${row.summary ?? ''} ${cells}`.toLowerCase()
  }

  const earlyRows = (auditResult?.consolidated_report ?? []).filter(row => row.audit_flag === EARLY_FLAG)
  const earlyByEmployee = new Map<string, AuditRow[]>()
  earlyRows.forEach(row => {
    const key = String(row.employee_id)
    earlyByEmployee.set(key, [...(earlyByEmployee.get(key) ?? []), row])
  })

  const query = search.trim().toLowerCase()
  const visible = findings
    .map((row, index) => ({ row, index }))
    .filter(({ row }) => !topicFilter || row.issue === topicFilter)
    .filter(({ row }) => !query || searchText(row).includes(query))


  const knownTopics = FINDING_TOPICS.map(([name]) => name)
  const otherTopics = [...new Set(findings.map(row => String(row.issue)))].filter(
    name => !knownTopics.includes(name)
  )
  const groups = [...knownTopics, ...otherTopics]
    .map(name => ({
      name,
      category: FINDING_TOPICS.find(([topic]) => topic === name)?.[1] ?? '',
      items: visible.filter(({ row }) => row.issue === name),
    }))
    .filter(group => group.items.length > 0)

  const earlyEmployees = [...earlyByEmployee.entries()]
    .filter(() => !topicFilter || topicFilter === EARLY_FLAG)
    .filter(([, rows]) => {
      if (!query) return true
      const text = rows
        .map(row => `${row.employee_name ?? ''} ${row.employee_id ?? ''} ${row.system ?? ''} ${EARLY_FLAG}`)
        .join(' ')
        .toLowerCase()
      return text.includes(query)
    })

  const topicsInResult = [...knownTopics, ...otherTopics].filter(name =>
    findings.some(row => row.issue === name)
  )

  const toggle = <T,>(set: Set<T>, value: T, update: (next: Set<T>) => void) => {
    const next = new Set(set)
    if (next.has(value)) next.delete(value)
    else next.add(value)
    update(next)
  }

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Evidence & Findings</h2>
        </div>
        <span className="data-label">
          {findings.length} findings · {topicsInResult.length} topics
        </span>
      </div>

      <section className="panel">
        <div className="finding-toolbar">
          <input
            type="search"
            value={search}
            placeholder="Search name, ID, finding..."
            onChange={event => setSearch(event.target.value)}
            aria-label="Search findings"
          />
          <select
            value={topicFilter}
            onChange={event => setTopicFilter(event.target.value)}
            aria-label="Filter by finding"
          >
            <option value="">All findings</option>
            {topicsInResult.map(name => (
              <option key={name} value={name}>{name}</option>
            ))}
            {earlyByEmployee.size > 0 && <option value={EARLY_FLAG}>{EARLY_FLAG} (flag)</option>}
          </select>
          {(query || topicFilter) && (
            <span className="finding-toolbar-count">
              {topicFilter === EARLY_FLAG
                ? `${earlyEmployees.length} flagged employee${earlyEmployees.length === 1 ? '' : 's'}`
                : `${visible.length} of ${findings.length} findings`}
            </span>
          )}
        </div>

        {groups.length === 0 && earlyEmployees.length === 0 && (
          <p className="empty-table">{findings.length ? 'No matching findings' : 'No findings'}</p>
        )}

        {earlyEmployees.length > 0 && (() => {
          const isOpen = !closedTopics.has(EARLY_FLAG)
          const showAll = expandedTopics.has(EARLY_FLAG) || query !== ''
          const shown = showAll ? earlyEmployees : earlyEmployees.slice(0, FIRST_SHOWN)
          const hidden = earlyEmployees.length - shown.length

          return (
            <div className="finding-group">
              <button
                type="button"
                className="finding-group-header"
                onClick={() => toggle(closedTopics, EARLY_FLAG, setClosedTopics)}
                aria-expanded={isOpen}
              >
                {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                <Flag size={16} className="finding-group-icon" />
                <span className="finding-group-name">{EARLY_FLAG}</span>
                <span className="finding-chip">Flag</span>
                <span className="finding-group-count">
                  {earlyEmployees.length} employee{earlyEmployees.length === 1 ? '' : 's'}
                </span>
              </button>
              <p className="finding-group-summary">
                Accounts disabled while the employee was still working. Confirm why.
              </p>

              {isOpen && (
                <>
                  {shown.map(([employeeId, rows]) => {
                    const status = statusByEmployee.get(employeeId)
                    return (
                      <div className="finding-item" key={employeeId}>
                        <p className="finding-employee">
                          <User size={14} />
                          <strong>{String(rows[0].employee_name ?? '-')}</strong>
                          <span className="finding-employee-id">({employeeId})</span>
                          {status !== undefined && <StatusBadge status={displayStatus(status)} />}
                        </p>
                        <table className="evidence-table">
                          <thead>
                            <tr>
                              <td>System</td>
                              <td>Last working day</td>
                              <td>Disabled at</td>
                            </tr>
                          </thead>
                          <tbody>
                            {rows.map((row, rowIndex) => (
                              <tr key={rowIndex}>
                                <td className="evidence-label">{String(row.system ?? '-')}</td>
                                <td>{String(row.last_working_day ?? '—')}</td>
                                <td className="evidence-bad">{earlyDisableText(row)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )
                  })}

                  {hidden > 0 && (
                    <button
                      type="button"
                      className="finding-show-more"
                      onClick={() => toggle(expandedTopics, EARLY_FLAG, setExpandedTopics)}
                    >
                      Show {hidden} more
                    </button>
                  )}
                  {showAll && !query && earlyEmployees.length > FIRST_SHOWN && (
                    <button
                      type="button"
                      className="finding-show-more"
                      onClick={() => toggle(expandedTopics, EARLY_FLAG, setExpandedTopics)}
                    >
                      Show less
                    </button>
                  )}
                </>
              )}
            </div>
          )
        })()}

        {groups.map(group => {
          const isOpen = !closedTopics.has(group.name)
          const showAll = expandedTopics.has(group.name) || query !== ''
          const shown = showAll ? group.items : group.items.slice(0, FIRST_SHOWN)
          const hidden = group.items.length - shown.length
          const employeeCount = new Set(group.items.map(({ row }) => String(row.employee_id))).size

          return (
            <div className="finding-group" key={group.name}>
              <button
                type="button"
                className="finding-group-header"
                onClick={() => toggle(closedTopics, group.name, setClosedTopics)}
                aria-expanded={isOpen}
              >
                {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                <AlertTriangle size={16} className="finding-group-icon" />
                <span className="finding-group-name">{group.name}</span>
                {group.category && <span className="finding-chip">{group.category}</span>}
                <span className="finding-group-count">
                  {employeeCount} employee{employeeCount === 1 ? '' : 's'}
                </span>
              </button>
              <p className="finding-group-summary">{String(group.items[0].row.summary ?? '')}</p>

              {isOpen && (
                <>
                  {shown.map(({ row, index }) => {
                    const view = evidenceViewOf(row)
                    const events =
                      row.issue === 'No Ticket for Terminated Employee'
                        ? relatedEvents[String(row.employee_id ?? '')] ?? []
                        : []
                    const followUp = row.recommended_follow_up
                    const note: TicketNote | undefined =
                      isTicketNoteFinding(row) && firstFindingOfTicket.get(ticketIdOf(row)) === index
                        ? ticketNotes[ticketIdOf(row)]
                        : undefined
                    const hasDetails = events.length > 0 || Boolean(followUp) || Boolean(note)
                    const detailsOpen = openDetails.has(index)
                    const status = statusByEmployee.get(String(row.employee_id))

                    return (
                      <div className="finding-item" key={index}>
                        <p className="finding-employee">
                          <User size={14} />
                          <strong>{String(row.employee_name ?? '-')}</strong>
                          <span className="finding-employee-id">({String(row.employee_id ?? '')})</span>
                          {status !== undefined && <StatusBadge status={displayStatus(status)} />}
                        </p>

                        {view ? (
                          <>
                            <table className="evidence-table">
                              <thead>
                                <tr>
                                  <td />
                                  {view.headers.map(header => (
                                    <td key={header}>{header}</td>
                                  ))}
                                </tr>
                              </thead>
                              <tbody>
                                {view.rows.map((evidenceRow, rowIndex) => (
                                  <tr key={rowIndex}>
                                    <td className="evidence-label">{evidenceRow.label}</td>
                                    {evidenceRow.cells.map((cell, cellIndex) => (
                                      <td
                                        key={cellIndex}
                                        className={
                                          cell.tone === 'bad' ? 'evidence-bad'
                                            : cell.tone === 'good' ? 'evidence-good'
                                              : cell.text === '—' ? 'evidence-empty' : ''
                                        }
                                      >
                                        {cell.text}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                            {view.check && (
                              <p className="finding-check">
                                <Search size={13} /> Check: {view.check}
                              </p>
                            )}
                          </>
                        ) : (
                    
                          <div className="finding-text">
                            <div>{withFileBadges(row.details)}</div>
                            <div>{withFileBadges(row.evidence_reference)}</div>
                          </div>
                        )}

                        {hasDetails && (
                          <button
                            type="button"
                            className="finding-details-toggle"
                            onClick={() => toggle(openDetails, index, setOpenDetails)}
                          >
                            {detailsOpen ? 'Hide details' : 'Show details'}
                          </button>
                        )}

                        {hasDetails && detailsOpen && (
                          <div className="finding-extra-block">
                            {note && (
                        <div className="ticket-note">
                          <div className="ticket-note-grid">
                            <div className="ticket-note-original">
                              <span>Closure note (original, from IT)</span>
                              {note.closure_note ?? '-'}
                            </div>
                            <div className="ticket-note-ai">
                              <span>AI summary · not used for Pass/Fail</span>
                              {note.ai_summary ? (
                                note.ai_summary
                              ) : note.ai_summary_rejected ? (
                                <>
                                  {note.ai_summary_rejected_text && (
                                    <del className="ai-summary-rejected-text">
                                      {note.ai_summary_rejected_text}
                                    </del>
                                  )}
                                  <div className="ai-summary-rejected">
                                    <strong>Rejected:</strong>{' '}
                                    {note.ai_summary_rejected_reason ?? 'it did not pass the summary checks'}
                                  </div>
                                </>
                              ) : (
                                'AI summary not available for this run.'
                              )}
                            </div>
                          </div>

                          {note.rule_check.length > 0 && (
                            <table className="ticket-note-check">
                              <thead>
                                <tr>
                                  <td>System</td>
                                  <td>Rule-based (used)</td>
                                  <td>AI reading</td>
                                  <td>Check</td>
                                </tr>
                              </thead>
                              <tbody>
                                {note.rule_check.map(check => (
                                  <tr key={check.system}>
                                    <td>{check.system}</td>
                                    <td>{check.rule}</td>
                                    <td>{check.ai ?? '-'}</td>
                                    <td
                                      className={
                                        check.agree === false ? 'text-fail' : check.agree ? 'text-pass' : ''
                                      }
                                    >
                                      {check.agree === null
                                        ? 'AI not run'
                                        : check.agree
                                          ? 'Agree'
                                          : 'Disagree, rule-based result kept'}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          )}
                        </div>
                      )}

                      {events.length > 0 && (
                        <div className="related-events">
                          <div className="related-events-title">Related IAM events ({events.length})</div>
                          <table>
                            <thead>
                              <tr>
                                <td>System</td>
                                <td>Account</td>
                                <td>Action</td>
                                <td>Disabled Time</td>
                                <td>Event Status</td>
                                <td>Ticket</td>
                              </tr>
                            </thead>
                            <tbody>
                              {events.map(event => (
                                <tr key={String(event.event_id)} title={`IAM event ${String(event.event_id ?? '')}`}>
                                  <td>{String(event.system ?? '-')}</td>
                                  <td>{String(event.account_id ?? '-')}</td>
                                  <td>{String(event.action ?? '-')}</td>
                                  <td>{String(event.event_at ?? '-')}</td>
                                  <td className={String(event.event_status) === 'Success' ? 'text-pass' : 'text-fail'}>
                                    {String(event.event_status ?? '-')}
                                  </td>
                                  <td className={String(event.ticket ?? '').includes('ot found') ? 'text-fail' : ''}>
                                    {String(event.ticket ?? '-')}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}

                      {followUp && (
                        <div className="finding-follow-up">
                          <strong>Follow-up:</strong> {String(followUp)}
                        </div>
                      )}
                          </div>
                        )}
                      </div>
                    )
                  })}

                  {hidden > 0 && (
                    <button
                      type="button"
                      className="finding-show-more"
                      onClick={() => toggle(expandedTopics, group.name, setExpandedTopics)}
                    >
                      Show {hidden} more
                    </button>
                  )}
                  {showAll && !query && group.items.length > FIRST_SHOWN && (
                    <button
                      type="button"
                      className="finding-show-more"
                      onClick={() => toggle(expandedTopics, group.name, setExpandedTopics)}
                    >
                      Show less
                    </button>
                  )}
                </>
              )}
            </div>
          )
        })}

        {!auditResult && <p className="data-footnote">Please upload files and run audit before viewing findings.</p>}
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Evidence sources</h3>
          </div>
        </div>
        <div className="source-list">
          {['Staff Termination Register',
          'IT Action Tickets', 'IAM Events', 'Account Inventory'].map(name => (
            <div key={name}><span className="source-dot" />{name}</div>
          ))}
        </div>
      </section>
    </div>
  )
}
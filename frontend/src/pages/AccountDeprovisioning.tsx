import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import DrillBar from '../components/common/DrillBar'
import type { AuditPageProps, AuditRow, DrillFilter } from '../types/audit'
import { accountTypeValue, displayStatus, matchesStatus, yesNoValue } from '../types/audit'


const SYSTEM_BADGE: Record<string, string> = {
  Email: 'system-email',
  SSO: 'system-sso',
  'Active Directory': 'system-ad',
  VPN: 'system-vpn',
  'Staff Badge': 'system-badge-card',
  Fingerprint: 'system-fingerprint',
  'Face Scan': 'system-face',
}


function evidenceParts(row: AuditRow) {
  const parts = String(row.evidence_reference ?? '').split(' | ')
  const value = (label: string) =>
    parts.find(part => part.startsWith(label))?.slice(label.length).trim() || 'Not available'

  return { iamEvent: value('IAM Event:'), ticket: value('Ticket:') }
}

const isMissing = (value: string) => value === 'Not available' || value === 'Not found'

function yesNoCell(value: unknown) {
  const text = String(value ?? '').trim()
  const answer = yesNoValue(value)

  if (text === '' || text === '-') return <td>-</td>
  if (!answer) return <td>{text}</td>

  return (
    <td>
      <span className={`yesno-badge ${answer === 'Yes' ? 'yesno-yes' : 'yesno-no'}`}>{answer}</span>
    </td>
  )
}

function timingText(row: AuditRow) {
  const hours = Number(row.assessment_elapsed_hours)

  if (row.assessment_elapsed_hours == null || Number.isNaN(hours)) return '-'


  if (row.deadline_hours == null) return `${Number(hours.toFixed(2))} h / -`

  const deadline = Number(row.deadline_hours)

  return (
    <span className={hours > deadline ? 'text-fail' : ''}>
      {`${Number(hours.toFixed(2))} h / ${Number(deadline.toFixed(1))} h`}
    </span>
  )
}

export default function AccountDeprovisioning({
  auditResult,
  filter,
  onClearFilter
}: AuditPageProps & { filter?: DrillFilter | null; onClearFilter?: () => void }) {

  const allRows = (auditResult?.consolidated_report ?? []).filter(
    row => row.control_id === 'User-Access-Deprovisioning'
  )
  const rows = allRows.filter(row =>
    (!filter?.system || row.system === filter.system) &&
    (!filter?.accountType || accountTypeValue(row.account_type) === filter.accountType) &&
    (!filter?.lateApproval || yesNoValue(row.late_disable_approved) === 'Yes') &&
    matchesStatus(row.status, filter?.status)
  )


  const employeeCell = (row: AuditRow) => (
    <td className="primary-cell">
      {String(row.employee_name ?? '-')}
      <div className="employee-id-sub">{String(row.employee_id ?? '-')}</div>
    </td>
  )

  const systemCell = (row: AuditRow) => (
    <td>
      <span className={`system-badge ${SYSTEM_BADGE[String(row.system)] ?? 'system-other'}`}>
        {String(row.system ?? '-')}
      </span>
    </td>
  )

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Account deprovisioning</h2>
          <p>Audit Disabled System for Individual Staff</p>
        </div>
      </div>


      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>1. Deprovisioning result</h3>
            <p>Was each account disabled by the deadline?</p>
          </div>
        </div>

        <DrillBar filter={filter} shown={rows.length} total={allRows.length} onClear={onClearFilter} />
        <DataTable
          key={JSON.stringify(filter)}
          searchable
          headers={[
            'Employee Name',
            'System',
            'Account Type',
            'Termination Date',
            'Last Working Day',
            'Deadline',
            'Disabled At',
            'Timing',
            'Status',
            'Late Approval',
            'Password Reset',
            'Audit Flag'
          ]}
        >
          {rows.map((row, i) => (
            <tr key={`${row.employee_id}-${row.system}-${i}`}>
              {employeeCell(row)}
              {systemCell(row)}
              <td>
                <span className={`account-type-badge ${String(row.account_type) === 'Privileged' ? 'type-privileged' : 'type-normal'}`}>
                  {String(row.account_type ?? '-')}
                </span>
              </td>

              <td className="date-cell">
                <span className="date-badge date-termination">
                  {String(row.termination_effective_at ?? 'N/A')}
                </span>
              </td>

              <td className="date-cell">

                <span
                  className={`date-badge ${
                    row.last_working_day === row.termination_effective_at
                      ? 'date-termination'
                      : 'date-last-working'
                  }`}
                >
                  {String(row.last_working_day ?? 'N/A')}
                </span>
              </td>

              <td className="date-cell">

                <span className="date-badge date-deadline">
                  {String(row.deadline_at ?? '-').slice(0, 16)}
                </span>
              </td>

              <td className="date-cell">
                {String(row.disabled_at || 'Not evidenced')}
              </td>

              <td className="date-cell">

                {timingText(row)}
              </td>

              <td>
                <StatusBadge status={displayStatus(row.status)} />
              </td>


              {yesNoCell(row.late_disable_approved)}
              {yesNoCell(row.password_reset)}

              <td className="audit-flag-cell">
                {String(row.audit_flag ?? '-')}
              </td>
            </tr>
          ))}
        </DataTable>

        {!auditResult && (
          <p className="data-footnote">
            No Audit Result, Please Upload Files
          </p>
        )}
      </section>


      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>2. Evidence</h3>
            <p>IAM event (when it was disabled) and inventory (status at snapshot)</p>
          </div>
        </div>

        <DataTable
          searchable
          headers={[
            'Employee Name',
            'System',
            'IAM Event',
            'Disabled At',
            'Ticket',
            'Inventory Status',
            'Snapshot At'
          ]}
        >
          {rows.map((row, i) => {
            const { iamEvent, ticket } = evidenceParts(row)
            return (
              <tr key={`${row.employee_id}-${row.system}-${i}`}>
                {employeeCell(row)}
                {systemCell(row)}
                <td className={isMissing(iamEvent) ? 'text-fail' : ''}>{iamEvent}</td>
                <td className="date-cell">{String(row.disabled_at || 'Not evidenced')}</td>
                <td className={isMissing(ticket) ? 'text-fail' : ''}>{ticket}</td>
                <td>
                  <span
                    className={`inventory-badge ${
                      String(row.inventory_status) === 'Disabled' ? 'inventory-disabled' : 'inventory-active'
                    }`}
                  >
                    {String(row.inventory_status ?? '-')}
                  </span>
                </td>
                <td className="date-cell">{String(row.snapshot_at ?? '-')}</td>
              </tr>
            )
          })}
        </DataTable>
      </section>

    </div>
  )
}
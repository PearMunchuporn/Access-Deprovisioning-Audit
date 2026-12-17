import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import DrillBar from '../components/common/DrillBar'
import type { AuditPageProps, DrillFilter } from '../types/audit'
import { displayStatus, matchesStatus } from '../types/audit'


const BADGE_CLASS: Record<string, string> = {
  Pass: 'pass',
  'Review Required': 'review-required',
  Fail: 'fail',
}

export default function EmployeeAudit({ auditResult, filter, onClearFilter }: AuditPageProps & {
  filter?: DrillFilter | null
  onClearFilter?: () => void
}) {
  const allRows = auditResult?.final_summary ?? []
  const rows = allRows.filter(row => matchesStatus(row.overall_status, filter?.status))
  const systemRows = auditResult?.consolidated_report ?? []
  const findings = auditResult?.evidence_consistency ?? []


  const systemsOf = (employeeId: unknown) =>
    systemRows.filter(row => row.employee_id === employeeId)

  const findingCount = (employeeId: unknown) =>
    findings.filter(row => row.employee_id === employeeId).length

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Employee audit results</h2>
          <p>Result from auditing employee account deprovisioning across in-scope systems</p>
          <p className="badge-legend">
            System badge color:
            <span className="status-badge pass">Pass</span>
            <span className="status-badge review-required">Review Required</span>
            <span className="status-badge fail">Fail</span>
          </p>
        </div>
      </div>

      <section className="panel">
        <DrillBar filter={filter} shown={rows.length} total={allRows.length} onClear={onClearFilter} />
        <DataTable key={JSON.stringify(filter)} searchable headers={['Employee', 'Last Working Day', 'Systems', 'Findings', 'Overall']}>
          {rows.map((row, i) => {
            const firstSystem = systemRows.find(item => item.employee_id === row.employee_id)
            const count = findingCount(row.employee_id)

            return (
              <tr key={String(row.employee_id ?? i)}>
                <td className="primary-cell">
                  {String(row.employee_name ?? 'Name unavailable')}
                  <div className="employee-id-sub">{String(row.employee_id ?? '-')}</div>
                </td>
                <td>{String(firstSystem?.last_working_day ?? '-')}</td>
                <td className="system-badges-cell">
                  <div className="system-badges">
                    {systemsOf(row.employee_id).map((result, n) => {
                      const status = displayStatus(result.status)
                      return (
                        <span
                          key={`${result.system}-${n}`}
                          className={`status-badge ${BADGE_CLASS[status] ?? ''}`}
                          title={`${result.system}: ${status}`}
                        >
                          {String(result.system)}
                        </span>
                      )
                    })}
                  </div>
                </td>
                <td>
                  {count > 0 ? <span className="status-badge review-required">{count}</span> : count}
                </td>
                <td><StatusBadge status={displayStatus(row.overall_status)} /></td>
              </tr>
            )
          })}
        </DataTable>

        {!auditResult && <p className="data-footnote">No audit result. Please upload files and run the audit first.</p>}
      </section>

      
    </div>
  )
}
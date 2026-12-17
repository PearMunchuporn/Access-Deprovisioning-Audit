import SummaryCards from '../components/dashboard/SummaryCards'
import AuditCharts from '../components/dashboard/AuditCharts'
import AccountTypeCards from '../components/dashboard/AccountTypeCards'

import DataTable from '../components/common/DataTable'
import StatusBadge from '../components/common/StatusBadge'
import type { AuditPageProps, DrillFilter, PageKey } from '../types/audit'
import { displayStatus } from '../types/audit'

export default function Dashboard({ auditResult, onDrill }: AuditPageProps & {
  onDrill?: (page: PageKey, filter: DrillFilter) => void
}) {
  const rows = auditResult?.final_summary ?? []
  const accountRows = (auditResult?.consolidated_report ?? []).filter(
    row => row.control_id === 'User-Access-Deprovisioning'
  )

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Identity Access Management Overview</h2>
          <p>Result from auditing employee account deprovisioning across in-scope systems</p>
        </div>
        <span className="data-label"><i />{auditResult ? 'Latest Audit Result' : 'Awaiting Audit Data'}</span>
      </div>

      <SummaryCards rows={rows} onDrill={status => onDrill?.('employees', { status })} />
      <AccountTypeCards rows={accountRows} onDrill={filter => onDrill?.('deprovisioning', filter)} />
      <AuditCharts
        rows={rows}
        systemRows={auditResult?.consolidated_report ?? []}
        onStatus={status => onDrill?.('employees', { status })}
        onSystem={(system, status) => onDrill?.('deprovisioning', { system, status })}
      />

      <section className="panel">
        <div className="panel-heading">
          <div><h3>Employee Identity Access Management Summary</h3></div>
        </div>

        <DataTable searchable headers={['Employee Name', 'Employee ID', 'Access Deprovisioning', 'Overall Status']}>
          {rows.map((row, i) => (
            <tr key={String(row.employee_id ?? i)}>
              <td className="primary-cell">{String(row.employee_name ?? 'Name unavailable')}</td>
              <td>{String(row.employee_id ?? '-')}</td>
              <td><StatusBadge status={displayStatus(row.deprovisioning_status)} /></td>
              <td><StatusBadge status={displayStatus(row.overall_status)} /></td>
            </tr>
          ))}
        </DataTable>


      </section>
    </div>
  )
}
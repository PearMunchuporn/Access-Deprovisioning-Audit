import { Users, CheckCircle2, XCircle, AlertCircle } from 'lucide-react'
import type { AuditRow, DrillFilter } from '../../types/audit'

export default function SummaryCards({ rows, onDrill }: {
  rows: AuditRow[]
  onDrill?: (status: DrillFilter['status']) => void
}) {
  const count = (status: string) => rows.filter(row => String(row.overall_status ?? '').toLowerCase() === status).length

  const cards = [
    { label: 'Total Employees', value: String(rows.length), icon: Users, tone: 'blue' },
    { label: 'Pass', value: String(count('pass')), icon: CheckCircle2, tone: 'green' },
    { label: 'Fail', value: String(count('fail')), icon: XCircle, tone: 'red' },
    { label: 'Review Required', value: 
      String(rows.filter(row => ['review_required','reviewed_required'].includes(String(row.overall_status ?? '').toLowerCase())).length), icon: AlertCircle, tone: 'amber' },
  ]

  return <div className="summary-grid">
  {cards.map(({ label, value, icon: Icon, tone }) => 
  <div
        className={`summary-card${label !== 'Total Employees' ? ' clickable' : ''}`}
        key={label}
        title={label !== 'Total Employees' ? `Show ${label} employees` : undefined}
        onClick={() => label !== 'Total Employees' && onDrill?.(label as DrillFilter['status'])}
      >
        <div className={`summary-icon ${tone}`}>
          <Icon size={19} />
        </div>
  <div>
    <span>{label}</span><strong>{value}</strong>
      </div>
    </div>)}
  </div>
}
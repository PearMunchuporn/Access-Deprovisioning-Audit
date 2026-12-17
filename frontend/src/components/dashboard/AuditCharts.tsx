import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, BarChart, Bar, XAxis, YAxis, CartesianGrid, Legend } from 'recharts'
import type { AuditRow, DrillFilter } from '../../types/audit'

export default function AuditCharts({
  rows,
  systemRows = [],
  onStatus,
  onSystem
}: {
  rows: AuditRow[]
  systemRows?: AuditRow[]
  onStatus?: (status: DrillFilter['status']) => void
  onSystem?: (system: string, status: DrillFilter['status']) => void
}) {

  if (!rows || rows.length === 0) {
    return (
      <div className="charts-grid">
        <section className="panel chart-panel">
          <div className="panel-heading">
            <h3>Overall Identity Access</h3>
          </div>
          <div className="chart-empty">
            <p>No audit data available</p>
            <span>Please upload files and run the audit to view charts.</span>
          </div>
        </section>

        <section className="panel chart-panel">
          <div className="panel-heading">
            <h3>Results by System</h3>
          </div>
          <div className="chart-empty">
            <p>No audit data available</p>
            <span>Please upload files and run the audit to view charts.</span>
          </div>
        </section>
      </div>
    )
  }

  const count = (status: string) =>
    rows.filter(row => String(row.overall_status ?? '').toLowerCase() === status).length

  const statusData = [
    { name: 'Pass', value: count('pass'), color: '#16a36a' },
    { name: 'Fail', value: count('fail'), color: '#dc5555' },
    {
      name: 'Review Required',
      value: rows.filter(row =>
        ['review_required', 'reviewed_required'].includes(
          String(row.overall_status ?? '').toLowerCase()
        )
      ).length,
      color: '#d99a27'
    }
  ]

 
  const systemStatus = (row: AuditRow) => String(row.status ?? '').toLowerCase()
  const systems = [...new Set(systemRows.map(row => String(row.system ?? '')).filter(Boolean))]

  const systemData = systems.map(system => {
    const systemAccounts = systemRows.filter(row => String(row.system ?? '') === system)
    return {
      system,
      pass: systemAccounts.filter(row => systemStatus(row) === 'pass').length,
      fail: systemAccounts.filter(row => systemStatus(row) === 'fail').length,
      review: systemAccounts.filter(row =>
        ['review_required', 'reviewed_required'].includes(systemStatus(row))
      ).length
    }
  }).sort((a, b) => b.fail - a.fail || b.review - a.review || a.system.localeCompare(b.system))

  return (
    <div className="charts-grid">
      <section className="panel chart-panel">
        <div className="panel-heading">
          <div>
            <h3>Overall Identity Access</h3>
          </div>
        </div>
        <div className="chart-area">
          <ResponsiveContainer width="100%" height={230}>
            <PieChart>
              <Pie data={statusData} dataKey="value" nameKey="name" innerRadius={65} outerRadius={88} paddingAngle={3}
                className="clickable" onClick={item => onStatus?.(item.name as DrillFilter['status'])}>
                {statusData.map(item => (
                  <Cell key={item.name} fill={item.color} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
          <div className="chart-legend">
            {statusData.map(item => (
              <div key={item.name} className="clickable" onClick={() => onStatus?.(item.name as DrillFilter['status'])}>
                <i style={{ background: item.color }} />
                {item.name}
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="panel chart-panel">
        <div className="panel-heading">
          <div>
            <h3>Results by System</h3>
            <p>Accounts per system by result, most Fail first</p>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={Math.max(250, systemData.length * 28 + 60)}>
          <BarChart data={systemData} layout="vertical" margin={{ top: 8, right: 16, left: 8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#edf0f4" />
            <XAxis type="number" allowDecimals={false} tick={{ fontSize: 13 }} />
            <YAxis type="category" dataKey="system" width={150} interval={0} tick={{ fontSize: 13 }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 13 }} />
            <Bar dataKey="pass" name="Pass" stackId="result" fill="#16a36a" className="clickable"
              onClick={item => onSystem?.(String(item.system), 'Pass')} />
            <Bar dataKey="fail" name="Fail" stackId="result" fill="#dc5555" className="clickable"
              onClick={item => onSystem?.(String(item.system), 'Fail')} />
            <Bar dataKey="review" name="Review Required" stackId="result" fill="#d99a27" radius={[0, 4, 4, 0]} className="clickable"
              onClick={item => onSystem?.(String(item.system), 'Review Required')} />
          </BarChart>
        </ResponsiveContainer>
      </section>
    </div>
  )
}
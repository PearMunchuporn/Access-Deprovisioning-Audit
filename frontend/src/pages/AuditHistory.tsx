import { useEffect, useState } from 'react'

import DataTable from '../components/common/DataTable'
import { getHistory } from '../services/auditApi'
import type { AuditRun } from '../types/audit'

function formatTime(value: string | null) {
  if (!value) return '-'
  return new Date(value).toLocaleString('en-GB', { timeZone: 'Asia/Bangkok' })
}

function statusClass(status: string) {
  if (status === 'Completed') return 'pass'
  if (status === 'Failed') return 'fail'
  return 'review-required'
}

export default function AuditHistory() {
  const [runs, setRuns] = useState<AuditRun[]>([])
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    getHistory()
      .then(setRuns)
      .catch(() => setError('Cannot load audit history.'))
      .finally(() => setLoaded(true))
  }, [])

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Audit history</h2>
          <p>History of audit runs</p>
        </div>
        <span className="data-label">{runs.length} runs</span>
      </div>

      <section className="panel">
        <DataTable searchable headers={['Run ID', 'Engagement', 'Started At', 'Completed At', 'Status', 'Details']}>
          {runs.map(run => (
            <tr key={run.AuditRunID}>
              <td>{run.AuditRunID}</td>
              <td className="primary-cell">{run.EngagementID} - {run.EngagementName}</td>
              <td>{formatTime(run.StartedAt)}</td>
              <td>{formatTime(run.CompletedAt)}</td>
              <td><span className={`status-badge ${statusClass(run.Status)}`}>{run.Status}</span></td>
              <td>{run.LastEvent ?? '-'}</td>
            </tr>
          ))}
        </DataTable>

        {error && <p className="data-footnote">{error}</p>}
        {!error && loaded && runs.length === 0 && (
          <p className="data-footnote">You have not run any audit yet.</p>
        )}
      </section>
    </div>
  )
}
import { Eye } from 'lucide-react'

import DataTable from '../components/common/DataTable'
import type { Engagement } from '../types/audit'

export default function EngagementResult({
  engagements,
  onView,
}: {
  engagements: Engagement[]
  onView: (engagementId: string) => void
}) {
  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Engagement result</h2>
          <p>List of engagements with audit results</p>
        </div>
        <span className="data-label">{engagements.length} engagements</span>
      </div>

      <section className="panel">
        <DataTable searchable unsortableHeaders={['Action']} headers={['Engagement ID', 'Name', 'Status', 'Action']}>
          {engagements.map(engagement => (
            <tr key={engagement.EngagementID}>
              <td>{engagement.EngagementID}</td>
              <td className="primary-cell">{engagement.EngagementName}</td>
              <td><span className="status-badge pass">{engagement.Status}</span></td>
              <td>
                <button
                  type="button"
                  className="view-button"
                  onClick={() => onView(engagement.EngagementID)}
                >
                  <Eye size={16} />View
                </button>
              </td>
            </tr>
          ))}
        </DataTable>
      </section>
    </div>
  )
}
import { X } from 'lucide-react'
import type { DrillFilter } from '../../types/audit'


export default function DrillBar({ filter, shown, total, onClear }: {
  filter: DrillFilter | null | undefined
  shown: number
  total: number
  onClear?: () => void
}) {
  if (!filter || (!filter.status && !filter.system && !filter.accountType && !filter.lateApproval)) return null
  return (
    <div className="drill-bar">
      <span>From Dashboard:</span>
      {filter.system && <span className="drill-chip">System: {filter.system}</span>}
      {filter.accountType && <span className="drill-chip">Account Type: {filter.accountType}</span>}
      {filter.lateApproval && <span className="drill-chip">Late Approval: Yes</span>}
      {filter.status && <span className="drill-chip">Status: {filter.status}</span>}
      <span className="drill-count">{shown} of {total}</span>
      <button type="button" onClick={onClear}><X size={14} /> Show all</button>
    </div>
  )
}
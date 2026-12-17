
import type { AuditStatus } from '../../types/audit'

export default function StatusBadge({ status }: { status: AuditStatus }) {
  return <span className={`status-badge ${status.toLowerCase().replace(/\s+/g, '-')}`}>{status}</span>
}

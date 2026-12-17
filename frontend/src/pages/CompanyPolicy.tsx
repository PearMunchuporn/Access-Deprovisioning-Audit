import { useEffect, useState } from 'react'
import { Lock } from 'lucide-react'
import { getPolicy, savePolicy } from '../services/auditApi'
import type { CompanyPolicyValues, PolicyResponse } from '../types/audit'

const SUGGESTED: CompanyPolicyValues = {
  HrRecordDeadline: '18:00',
  TicketOpenHours: 2,
  PrivilegedDeadline: '20:00',
  NormalDeadline: '23:59',
  StaffBadgeRequired: false,
  FingerprintRequired: false,
  FaceScanRequired: false,
}

const PHYSICAL_METHODS: ['StaffBadgeRequired' | 'FingerprintRequired' | 'FaceScanRequired', string][] = [
  ['StaffBadgeRequired', 'Staff Badge'],
  ['FingerprintRequired', 'Fingerprint'],
  ['FaceScanRequired', 'Face Scan'],
]

const TICKET_HOURS = [1, 2, 3, 4, 5, 6, 7, 8]

// 00:00, 00:30, ... 23:30, 23:59 (plus a saved value that is not in the list).
function timeOptions(current: string) {
  const options: string[] = []
  for (let minutes = 0; minutes < 24 * 60; minutes += 30) {
    options.push(`${String(Math.floor(minutes / 60)).padStart(2, '0')}:${minutes % 60 ? '30' : '00'}`)
  }
  options.push('23:59')
  if (current && !options.includes(current)) options.push(current)
  return options.sort()
}

function thaiDateTime(value: string) {
  return new Date(value).toLocaleString('en-GB', {
    timeZone: 'Asia/Bangkok',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}


function readError(error: unknown) {
  try {
    const detail = JSON.parse((error as Error).message).detail
    return {
      message: String(detail?.message ?? detail ?? 'Cannot save the company policy.'),
      errors: (detail?.errors ?? {}) as Record<string, string>,
    }
  } catch {
    return { message: 'Cannot save the company policy.', errors: {} }
  }
}

function PolicyRow({ label, help, error, children }: {
  label: string
  help: string
  error?: string
  children: React.ReactNode
}) {
  return (
    <div className="policy-row">
      <div>
        <div className="policy-label">{label}</div>
        <div className="policy-help">{help}</div>
      </div>
      <div>
        <div className="policy-input-line">{children}</div>
        {error && <div className="policy-error">{error}</div>}
      </div>
    </div>
  )
}

export default function CompanyPolicyPage({ engagementId }: { engagementId: string }) {
  const [data, setData] = useState<PolicyResponse | null>(null)
  const [values, setValues] = useState<CompanyPolicyValues>(SUGGESTED)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [message, setMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null)
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)

  function show(response: PolicyResponse) {
    setData(response)
    setValues({ ...SUGGESTED, ...(response.policy ?? {}) })
  }

  useEffect(() => {
    setData(null)
    setErrors({})
    setMessage(null)
    setLoadError('')
    if (!engagementId) return

    let cancelled = false
    getPolicy(engagementId)
      .then(response => { if (!cancelled) show(response) })
      .catch(error => { if (!cancelled) setLoadError(readError(error).message) })

    return () => { cancelled = true }
  }, [engagementId])

  function change<K extends keyof CompanyPolicyValues>(field: K, value: CompanyPolicyValues[K]) {
    setValues(current => ({ ...current, [field]: value }))
    setErrors(current => ({ ...current, [field]: '' }))
    setMessage(null)
  }

  async function save() {
    setSaving(true)
    setErrors({})
    setMessage(null)
    try {
      show(await savePolicy(engagementId, values))
      setMessage({ text: 'Policy saved.', type: 'success' })
    } catch (error) {
      const { message, errors } = readError(error)
      setErrors(errors)
      setMessage({ text: message, type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  if (!engagementId) {
    return <p className="data-footnote">Select an engagement to view its company policy.</p>
  }
  if (loadError) return <div className="notice notice-error">{loadError}</div>
  if (!data) return null

  const canEdit = data.can_edit
  const timeSelect = (field: 'HrRecordDeadline' | 'PrivilegedDeadline' | 'NormalDeadline') => (
    <select
      className="policy-input"
      value={values[field]}
      disabled={!canEdit || saving}
      onChange={event => change(field, event.target.value)}
      aria-label={field}
    >
      {timeOptions(values[field]).map(time => <option key={time} value={time}>{time}</option>)}
    </select>
  )

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Deadline for Terminated Employee</h3>
          </div>
          {canEdit ? (
            <span className="policy-badge policy-badge-edit">Manager · can edit</span>
          ) : (
            <span className="policy-badge">
              <Lock size={13} /> View only · Manager: {data.manager?.AuditorName ?? 'not assigned'}
            </span>
          )}
        </div>

        <p className="policy-note">All times are Thai time on the employee's last working day (LWD).</p>

        {!data.policy && (
          <div className="notice notice-error policy-not-set">
            {canEdit
              ? 'No policy saved yet. Review the values and press Save policy. Audits cannot run until the policy is saved.'
              : 'The manager has not saved a policy yet. Audits cannot run until the policy is saved.'}
          </div>
        )}

        <PolicyRow
          label="HR record deadline"
          help="HR records the leaver by this time"
          error={errors.HrRecordDeadline}
        >
          <span>By</span> {timeSelect('HrRecordDeadline')} <span>on last working day</span>
        </PolicyRow>

        <PolicyRow
          label="Ticket open deadline"
          help="Service desk opens the IT ticket after the HR record"
          error={errors.TicketOpenHours}
        >
          <span>Within</span>
          <select
            className="policy-input policy-input-small"
            value={values.TicketOpenHours}
            disabled={!canEdit || saving}
            onChange={event => change('TicketOpenHours', Number(event.target.value))}
            aria-label="TicketOpenHours"
          >
            {TICKET_HOURS.map(hours => <option key={hours} value={hours}>{hours}</option>)}
          </select>
          <span>hours after HR record</span>
        </PolicyRow>

        <PolicyRow
          label="Privileged account deadline"
          help="Admin accounts are disabled by this time"
          error={errors.PrivilegedDeadline}
        >
          <span>By</span> {timeSelect('PrivilegedDeadline')} <span>on last working day</span>
        </PolicyRow>

        <PolicyRow
          label="Normal account deadline"
          help="All other accounts are disabled by this time"
          error={errors.NormalDeadline}
        >
          <span>By</span> {timeSelect('NormalDeadline')} <span>on last working day</span>
        </PolicyRow>

        <PolicyRow
          label="Physical access required"
          help="Every leaver must have each ticked access in the Account Inventory"
        >
          {PHYSICAL_METHODS.map(([field, label]) => (
            <label key={field} className="policy-check">
              <input
                type="checkbox"
                checked={values[field]}
                disabled={!canEdit || saving}
                onChange={event => change(field, event.target.checked)}
              />
              {label}
            </label>
          ))}
        </PolicyRow>

        <div className="policy-actions">
          {canEdit && (
            <button className="run-audit-button" onClick={save} disabled={saving}>
              {saving ? 'Saving...' : 'Save policy'}
            </button>
          )}
          {message && (
            <span className={message.type === 'error' ? 'policy-error' : 'policy-saved-message'}>
              {message.text}
            </span>
          )}
          {data.policy && !message && (
            <span className="policy-saved">
              Last saved {thaiDateTime(data.policy.UpdatedAt)} by {data.policy.UpdatedByName}
            </span>
          )}
        </div>
      </section>
    </div>
  )
}
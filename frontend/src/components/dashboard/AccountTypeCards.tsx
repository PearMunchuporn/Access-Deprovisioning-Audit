import type { MouseEvent } from 'react'
import type { AuditRow, DrillFilter } from '../../types/audit'
import { accountTypeValue, displayStatus, yesNoValue } from '../../types/audit'


type Props = {
  rows: AuditRow[] 
  onDrill?: (filter: DrillFilter) => void
}

function countByStatus(rows: AuditRow[]) {
  const count = { Pass: 0, Fail: 0, Review: 0 }
  rows.forEach(row => {
    const status = displayStatus(row.status)
    if (status === 'Pass') count.Pass += 1
    else if (status === 'Fail') count.Fail += 1
    else if (status === 'Review Required') count.Review += 1
  })
  return count
}

export default function AccountTypeCards({ rows, onDrill }: Props) {
  const privileged = rows.filter(row => accountTypeValue(row.account_type) === 'Privileged')
  const normal = rows.filter(row => accountTypeValue(row.account_type) === 'Normal')
  const approved = rows.filter(row => yesNoValue(row.late_disable_approved) === 'Yes')
  const unknownType = rows.length - privileged.length - normal.length

  const drill = (filter: DrillFilter) => (event: MouseEvent) => {
    event.stopPropagation()
    onDrill?.(filter)
  }

  const typeCard = (
    label: string,
    accountType: 'Privileged' | 'Normal',
    list: AuditRow[],
    tone: string
  ) => {
    const count = countByStatus(list)
    return (
      <div
        className={`account-card ${tone}`}
        role="button"
        tabIndex={0}
        onClick={drill({ accountType })}
        onKeyDown={event => { if (event.key === 'Enter') onDrill?.({ accountType }) }}
      >
        <div className="account-card-label">{label}</div>
        <div className="account-card-number">{list.length}<small>accounts</small></div>
        <div className="account-card-pills">
          <button type="button" className="account-pill pill-pass" onClick={drill({ accountType, status: 'Pass' })}>
            {count.Pass} Pass
          </button>
          <button type="button" className="account-pill pill-fail" onClick={drill({ accountType, status: 'Fail' })}>
            {count.Fail} Fail
          </button>
          <button type="button" className="account-pill pill-review" onClick={drill({ accountType, status: 'Review Required' })}>
            {count.Review} Review
          </button>
        </div>
        <div className="account-card-hint">Click to open Account Deprovisioning</div>
      </div>
    )
  }

  const approvedCount = countByStatus(approved)

  return (
    <div>
    <div className="account-cards">
      {typeCard('Privileged accounts', 'Privileged', privileged, 'account-card-privileged')}
      {typeCard('Normal accounts', 'Normal', normal, 'account-card-normal')}

      <div
        className="account-card account-card-exception"
        role="button"
        tabIndex={0}
        onClick={drill({ lateApproval: true })}
        onKeyDown={event => { if (event.key === 'Enter') onDrill?.({ lateApproval: true }) }}
      >
        <div className="account-card-label">Approved late disable</div>
        <div className="account-card-number">{approved.length}<small>accounts</small></div>
        <div className="account-card-pills">
          <button type="button" className="account-pill pill-review" onClick={drill({ lateApproval: true, status: 'Review Required' })}>
            {approvedCount.Review} Valid
          </button>
          <button type="button" className="account-pill pill-fail" onClick={drill({ lateApproval: true, status: 'Fail' })}>
            {approvedCount.Fail} Invalid
          </button>
        </div>
        <div className="account-card-note">
          Valid = approval + password reset on time → Review
          <br />
          Invalid = one missing → Fail
        </div>
      </div>
    </div>
    {unknownType > 0 && (
      <p className="account-cards-note">
        {unknownType} {unknownType === 1 ? 'account has' : 'accounts have'} a blank or invalid account type,
        so {unknownType === 1 ? 'it is' : 'they are'} not counted as Privileged or Normal.
      </p>
    )}
    </div>
  )
}
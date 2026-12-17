export type AuditStatus =
  | 'Pass'
  | 'Fail'
  | 'Review Required'
  | 'REVIEW_REQUIRED'
  | 'Reviewed_Required'
  | 'Unknown'

export type PageKey =
  | 'dashboard'
  | 'upload'
  | 'employees'
  | 'deprovisioning'
  | 'evidence'
  | 'reports'
  | 'history'
  | 'engagements'
  | 'policy'

export type AuditRow = Record<string, string | number | null | undefined>

export interface AuditResult {
  status: string
  message: string
  consolidated_report: AuditRow[]
  evidence_consistency: AuditRow[]
  disabled_access_summary: AuditRow[]
  final_summary: AuditRow[]
  finding_explanations?: AuditRow[]
  related_iam_events?: Record<string, AuditRow[]>
  ticket_notes?: Record<string, TicketNote>
}


export interface TicketNote {
  closure_note: string | null
  ai_summary: string | null
  ai_used: boolean

  ai_summary_rejected?: boolean
  ai_summary_rejected_text?: string | null
  ai_summary_rejected_reason?: string | null
  rule_check: {
    system: string
    rule: string
    ai: string | null
    agree: boolean | null
  }[]
}

export interface AuditPageProps {
  auditResult: AuditResult | null
}


export interface DrillFilter {
  status?: 'Pass' | 'Fail' | 'Review Required'
  system?: string
  accountType?: 'Privileged' | 'Normal'
  lateApproval?: boolean // true = only rows with an approved late disable
}

export function matchesStatus(value: unknown, status?: string) {
  return !status || displayStatus(value) === status
}

export function yesNoValue(value: unknown): 'Yes' | 'No' | null {
  const text = String(value ?? '').trim().toLowerCase()

  if (['yes', 'true', 'y', '1'].includes(text)) return 'Yes'
  if (['no', 'false', 'n', '0'].includes(text)) return 'No'
  return null
}


export function accountTypeValue(value: unknown): 'Privileged' | 'Normal' | null {
  const text = String(value ?? '').trim().toLowerCase()

  if (text === 'privileged') return 'Privileged'
  if (text === 'normal') return 'Normal'
  return null
}

export function displayStatus(value: unknown): AuditStatus {
  const status = String(value ?? '').trim().toLowerCase()

  if (status === 'pass') return 'Pass'
  if (status === 'fail') return 'Fail'

  if (
    status === 'review_required' ||
    status === 'reviewed_required' ||
    status === 'review required'
  ) {
    return 'Review Required'
  }

  return 'Unknown'
}

export interface Auditor {
  AuditorID: string
  AuditorName: string
}

export interface Engagement {
  EngagementID: string
  EngagementName: string
  Status: string
}

export interface AuditRun {
  AuditRunID: number
  EngagementID: string
  EngagementName: string
  StartedAt: string
  CompletedAt: string | null
  Status: string
  LastEvent: string | null
}

export interface CompanyPolicyValues {
  HrRecordDeadline: string    // "18:00" on the last working day
  TicketOpenHours: number     // hours after the HR record
  PrivilegedDeadline: string  // "20:00" on the last working day
  NormalDeadline: string      // "23:59" on the last working day
  StaffBadgeRequired: boolean // physical access every employee must have
  FingerprintRequired: boolean
  FaceScanRequired: boolean
}

export interface CompanyPolicy extends CompanyPolicyValues {
  UpdatedBy: string
  UpdatedByName: string
  UpdatedAt: string
}

export interface PolicyResponse {
  engagement_id: string
  manager: Auditor | null
  can_edit: boolean
  policy: CompanyPolicy | null
}
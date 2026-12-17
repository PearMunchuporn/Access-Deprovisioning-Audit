import { useState } from 'react'
import {
  FileSpreadsheet,
  UploadCloud,
  Play,
  CheckCircle2,
  Loader2
} from 'lucide-react'

import { uploadAuditFiles, runAudit } from '../services/auditApi'
import type { AuditResult } from '../types/audit'

const datasets = [
  { key: 'staff_termination_register', label: 'File: Staff Termination Register' },
  { key: 'it_action_tickets', label: 'File: IT Action Tickets' },
  { key: 'iam_events', label: 'File: IAM Events' },
  { key: 'account_inventory', label: 'File: Account Inventory Log' },
]

export default function UploadFiles({
  onAuditComplete,
  onEngagementDetected
}: {
  onAuditComplete: (result: AuditResult) => void
  onEngagementDetected: (engagementId: string) => void
}) {
  const [selected, setSelected] = useState<Record<string, File>>({})
  const [uploadedEngagementId, setUploadedEngagementId] = useState('')
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState<'success' | 'error' | ''>('')
  const [busy, setBusy] = useState(false)

  const [phase, setPhase] = useState<'idle' | 'uploading' | 'running'>('idle')

  function showMessage(text: string, type: 'success' | 'error') {
    setMessage(text)
    setMessageType(type)
  }

  function getErrorMessage(error: unknown, fallback: string): string {
    if (error instanceof Error) {
      try {
        const parsed = JSON.parse(error.message)

        return (
          parsed.detail?.message ??
          parsed.detail ??
          fallback
        )
      } catch {
        return error.message
      }
    }

    return fallback
  }

  async function handleUpload() {
    if (Object.keys(selected).length !== 4) {
      showMessage('Please select files for all 4 types.', 'error')
      return
    }

    setBusy(true)
    setPhase('uploading')
    setMessage('')
    setMessageType('')

    try {
      const result = await uploadAuditFiles(selected)

      setUploadedEngagementId(result.engagement?.engagement_id ?? '')

      showMessage(
        `${result.message ?? 'Upload completed successfully.'} (${result.engagement?.engagement_id} - ${result.engagement?.client_name})`,
        'success'
      )
    } catch (error) {
      showMessage(
        getErrorMessage(error, 'Upload failed.'),
        'error'
      )
    } finally {
      setBusy(false)
      setPhase('idle')
    }
  }

  async function handleRun() {
    if (!uploadedEngagementId) {
      showMessage('Please upload all 4 files first.', 'error')
      return
    }

    setBusy(true)
    setPhase('running')
    setMessage('')
    setMessageType('')

    try {
      const result = await runAudit(uploadedEngagementId) as AuditResult

      onAuditComplete(result)
      onEngagementDetected(uploadedEngagementId)

      showMessage(
        result.message ?? 'Audit completed successfully.',
        'success'
      )
    } catch (error) {
      showMessage(
        getErrorMessage(
          error,
          'Audit failed. Please upload all required files.'
        ),
        'error'
      )
    } finally {
      setBusy(false)
      setPhase('idle')
    }
  }

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Upload audit datasets</h2>
          <p>
            Upload all 4 required datasets for this engagement
          </p>
        </div>
      </div>

      <div className="upload-grid">
        {datasets.map(dataset => (
          <label className="upload-card" key={dataset.key}>
            <div className="upload-icon">
              <FileSpreadsheet size={20} />
            </div>

            <strong>{dataset.label}</strong>

            <span>Select file only .xlsx, .xls .csv</span>

            <input
              type="file"
              accept=".xlsx,.xls,.csv"
              disabled={busy}
              onChange={event => {
                const file = event.target.files?.[0]

                if (file) {
                  setSelected(current => ({
                    ...current,
                    [dataset.key]: file
                  }))

                  setUploadedEngagementId('')

                  setMessage('')
                  setMessageType('')
                }
              }}
            />

            <div className="file-selection">
              {selected[dataset.key] ? (
                <>
                  <CheckCircle2 size={15} />
                  {selected[dataset.key].name}
                </>
              ) : (
                <>
                  <UploadCloud size={15} />
                  Choose file
                </>
              )}
            </div>
          </label>
        ))}
      </div>

      <div className="action-row">
        <button
          className="upload-files-button"
          onClick={handleUpload}
          disabled={busy}
        >
          {phase === 'uploading' ? (
            <>
              <Loader2 size={16} className="spin" />
              Uploading files…
            </>
          ) : (
            <>
              <UploadCloud size={16} />
              Upload Files
            </>
          )}
        </button>

        <button
          className="run-audit-button"
          onClick={handleRun}
          disabled={busy || !uploadedEngagementId}
        >
          {phase === 'running' ? (
            <>
              <Loader2 size={16} className="spin" />
              Running audit…
            </>
          ) : (
            <>
              <Play size={16} />
              Run Audit
            </>
          )}
        </button>
      </div>

      {message && (
        <div className={`notice notice-${messageType}`}>
          {message}
        </div>
      )}
    </div>
  )
}
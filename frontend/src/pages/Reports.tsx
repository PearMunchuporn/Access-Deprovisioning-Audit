import { FileText, Download } from 'lucide-react'

import type { AuditPageProps, AuditRow, Engagement } from '../types/audit'

const reports = [
  ['Consolidated Audit Report', 'Consolidated Audit Report', 'consolidated_report'],
  ['Evidence Consistency Report', 'Evidence Consistency Report', 'evidence_consistency'],
  ['Disabled Access Summary', 'Disabled Access Summary', 'disabled_access_summary'],
  ['Final Employee Summary', 'Final Employee Summary', 'final_summary'],
] as const


function safeFileName(value: string) {
  return value.replace(/[\\/:*?"<>|]/g, '').replace(/\s+/g, ' ').trim()
}


function fileTimestamp() {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ` +
    `${pad(now.getHours())}-${pad(now.getMinutes())}-${pad(now.getSeconds())}`
  )
}


function downloadCsv(filename: string, rows: AuditRow[], engagement: Engagement | null) {
  if (!rows.length) return


  const headers = [...new Set(rows.flatMap(row => Object.keys(row)))].filter(
    header => header !== 'evidence_view'
  )
  const cell = (value: unknown) => `"${String(value ?? '').replace(/"/g, '""')}"`
  const metadataRow = engagement
    ? [['EngagementId', engagement.EngagementID, engagement.EngagementName].map(cell).join(',')]
    : []
  const csv = [...metadataRow, headers.map(cell).join(','), ...rows.map(row => headers.map(header => cell(row[header])).join(','))].join('\r\n')
  const url = URL.createObjectURL(new Blob(['﻿', csv], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

interface ReportsProps extends AuditPageProps {
  engagement: Engagement | null
}

export default function Reports({ auditResult, engagement }: ReportsProps) {

  const filePrefix = engagement
    ? safeFileName(`${engagement.EngagementID} - ${engagement.EngagementName}`)
    : ''

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <h2>Audit reports</h2>

        </div>
      </div>

      <div className="report-grid">
        {reports.map(([name, description, key]) => {
          const rows = auditResult?.[key] ?? []

          return (
            <section className="panel report-card" key={key}>
              <div className="report-icon"><FileText size={21} /></div>
              <div>
                <h3>{name}</h3>
                <p>{description}</p>
              </div>
              <button
                className="download-button"
                disabled={!rows.length}
                onClick={() =>
                  downloadCsv(
                    filePrefix
                      ? `${filePrefix} - ${fileTimestamp()} - ${name}.csv`
                      : `${key} - ${fileTimestamp()}.csv`,
                    rows,
                    engagement
                  )
                }
              >
                <Download size={16} />Download CSV
              </button>
              <span className="report-note">{rows.length ? `${rows.length} records` : 'Run Audit to generate report'}</span>
            </section>
          )
        })}
      </div>


    </div>
  )
}
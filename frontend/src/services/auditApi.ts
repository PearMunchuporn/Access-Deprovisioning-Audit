import type { CompanyPolicyValues } from '../types/audit'

declare global {
  interface ImportMetaEnv {
    readonly VITE_API_BASE_URL: string
  }

  interface ImportMeta {
    readonly env: ImportMetaEnv
  }
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL


async function request(path: string, init: RequestInit = {}) {
  return fetch(`${API_BASE_URL}${path}`, { ...init, credentials: 'include' })
}

async function readJson(response: Response, fallback: string) {
  if (!response.ok) {
    const message = await response.text()
    throw new Error(message || `${fallback} (${response.status})`)
  }
  return response.json()
}


export async function uploadAuditFiles(files: Record<string, File>, engagementId = '') {
  const form = new FormData()
  Object.entries(files).forEach(([dataset, file]) => form.append(dataset, file))
  if (engagementId) form.append('engagement_id', engagementId)

  const response = await request('/api/upload', {
    method: 'POST',
    body: form,
  })
  return readJson(response, 'Upload failed')
}

export async function runAudit(engagementId: string) {
  const response = await request(
    `/api/audit/run?engagement_id=${encodeURIComponent(engagementId)}`,
    { method: 'POST' },
  )
  return readJson(response, 'Audit failed')
}

export async function getMe() {
  return readJson(await request('/api/me'), 'Cannot identify the auditor')
}

export async function getEngagements() {
  return readJson(await request('/api/engagements'), 'Cannot load engagements')
}

export async function getHistory() {
  return readJson(await request('/api/history'), 'Cannot load audit history')
}

export async function getSavedResult(engagementId: string) {
  return readJson(
    await request(`/api/audit/result?engagement_id=${encodeURIComponent(engagementId)}`),
    'Cannot load the audit result',
  )
}
export async function getPolicy(engagementId: string) {
  return readJson(
    await request(`/api/policy?engagement_id=${encodeURIComponent(engagementId)}`),
    'Cannot load the company policy',
  )
}

export async function savePolicy(engagementId: string, policy: CompanyPolicyValues) {
  const response = await request(
    `/api/policy?engagement_id=${encodeURIComponent(engagementId)}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(policy),
    },
  )
  return readJson(response, 'Cannot save the company policy')
}
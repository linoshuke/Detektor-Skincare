/**
 * MOCK · CR-024 — Laporan error pengguna.
 * Endpoint laporan belum tersedia; modul ini hanya aktif dengan flag mock.
 */
import { isMockEnabled, MOCK_BADGE_TEXT } from '@/shared/lib/env'

export const REPORT_MOCK_BADGE = MOCK_BADGE_TEXT
const STORAGE_KEY = 'areal:mock:error-reports:v1'

export interface ErrorReportDraft {
  summary: string
  details?: string
  context?: string
  contact?: string
  imageName?: string
}

export interface ErrorReportRecord extends ErrorReportDraft {
  id: string
  status: 'Terbuka'
  createdAt: string
}

export function isReportMockEnabled(): boolean {
  return isMockEnabled('reports')
}

export function listMockErrorReports(): ErrorReportRecord[] {
  if (!isReportMockEnabled()) return []
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? (parsed as ErrorReportRecord[]) : []
  } catch {
    return []
  }
}

export function createMockErrorReport(draft: ErrorReportDraft): ErrorReportRecord {
  const record: ErrorReportRecord = {
    ...draft,
    id: `mock-report-${Date.now()}`,
    status: 'Terbuka',
    createdAt: new Date().toISOString(),
  }
  const items = listMockErrorReports()
  items.unshift(record)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, 50)))
  return record
}

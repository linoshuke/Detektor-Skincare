import { apiFetch } from '@/shared/services/api'

export interface DeleteMyDataResult {
  deleted: {
    checks: number
    check_events: number
    chat_sessions: number
    ocr_scans: number
    ocr_files: number
  }
}

export function deleteAllMyData(): Promise<DeleteMyDataResult> {
  return apiFetch<DeleteMyDataResult>('/api/v1/me/data', { method: 'DELETE' })
}

/**
 * Kontrak OCR yang dipakai bersama AttachmentSheet Fase 4c.
 * Upload/koreksi/analisis OCR penuh diimplementasikan pada Fase 4d.
 */
import { apiFetch } from '@/shared/services/api'

export interface OcrQuota {
  limit: number
  used: number
  remaining: number | null
  reset_at: string
}

export function getOcrQuota(): Promise<OcrQuota> {
  return apiFetch<OcrQuota>('/api/v1/checks/ocr-scans/quota')
}

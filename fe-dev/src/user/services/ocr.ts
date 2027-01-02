/**
 * Kontrak OCR (Fase 4d).
 *
 * Alur aktif:
 * 1. POST /checks/ocr-scans (multipart image)
 * 2. PATCH /checks/ocr-scans/{id} (koreksi field)
 * 3. POST /checks/ocr-scans/{id}/checks (analisis)
 *
 * Bukti: backend/API.md:41-44,199-203; backend/app/routers/checks.py:108-168.
 */
import { apiFetch } from '@/shared/services/api'
import type { CheckDetail } from './checks'

export interface OcrQuota {
  limit: number
  used: number
  remaining: number | null
  reset_at: string
}

export interface OcrImageInfo {
  width: number
  height: number
  original_bytes: number
  stored_bytes: number
}

export interface OcrCorrectionFields {
  brand?: string | null
  product_name?: string | null
  ingredients_text?: string | null
  bpom_number?: string | null
  expiry?: string | null
  pao_months?: number | null
}

export interface OcrScan {
  id: string
  check_id: string | null
  media_type: string
  sha256: string
  ocr_text: string
  extracted: Record<string, unknown>
  corrections: Record<string, unknown>
  image: OcrImageInfo
  quota: OcrQuota
  created_at: string | null
  updated_at: string | null
}

export type OcrCorrectionInput = Omit<OcrCorrectionFields, 'pao_months'> & {
  pao_months?: number | null
}

export function getOcrQuota(): Promise<OcrQuota> {
  return apiFetch<OcrQuota>('/api/v1/checks/ocr-scans/quota')
}

export function uploadOcrScan(image: Blob, filename = 'label.jpg'): Promise<OcrScan> {
  const form = new FormData()
  form.append('image', image, filename)
  return apiFetch<OcrScan>('/api/v1/checks/ocr-scans', {
    method: 'POST',
    body: form,
  })
}

export function updateOcrScan(
  scanId: string,
  corrections: OcrCorrectionInput,
): Promise<OcrScan> {
  return apiFetch<OcrScan>(`/api/v1/checks/ocr-scans/${encodeURIComponent(scanId)}`, {
    method: 'PATCH',
    body: JSON.stringify(corrections),
  })
}

export function createCheckFromOcrScan(scanId: string): Promise<CheckDetail> {
  return apiFetch<CheckDetail>(
    `/api/v1/checks/ocr-scans/${encodeURIComponent(scanId)}/checks`,
    { method: 'POST' },
  )
}

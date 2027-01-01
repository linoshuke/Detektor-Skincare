/**
 * Check/riwayat analisis — /api/v1/checks (Fase 4d-3, 4e).
 * Satu check = satu turn/user message (CR-023).
 */
import { apiFetch } from '@/shared/services/api'
import type { AgentReport, ProductCandidate } from '../types/analysis'

export type CheckStatus =
  | 'running'
  | 'completed'
  | 'needs_clarification'
  | 'pending_hitl'
  | 'failed'
  | (string & {})

export interface CheckSummary {
  id: string
  session_id: string | null
  context_check_id: string | null
  status: CheckStatus
  source: 'scanned' | 'searched' | (string & {})
  query: string
  intents: string[]
  verdict: Record<string, unknown> | null
  missing_data: string[]
  hitl: Record<string, unknown> | null
  error: string | null
  reply: string
  follow_ups: string[]
  created_at: string | null
  updated_at: string | null
  completed_at: string | null
}

export interface CheckDetail extends CheckSummary {
  report?: AgentReport
}

export interface CheckListResponse {
  items: CheckSummary[]
  limit: number
  offset: number
  next_offset: number | null
}

export type SelectCandidateResponse = CheckDetail

export function listChecks(
  options: { limit?: number; offset?: number; halalStatus?: string | null } = {},
): Promise<CheckListResponse> {
  const params = new URLSearchParams({
    limit: String(options.limit ?? 20),
    offset: String(options.offset ?? 0),
  })
  if (options.halalStatus) params.set('halal_status', options.halalStatus)
  return apiFetch<CheckListResponse>(`/api/v1/checks?${params.toString()}`)
}

export function getCheck(checkId: string): Promise<CheckDetail> {
  return apiFetch<CheckDetail>(`/api/v1/checks/${encodeURIComponent(checkId)}`)
}

export function selectCheckCandidate(
  checkId: string,
  selectedBarcode: string,
): Promise<SelectCandidateResponse> {
  return apiFetch<SelectCandidateResponse>(
    `/api/v1/checks/${encodeURIComponent(checkId)}/select-candidate`,
    {
      method: 'POST',
      body: JSON.stringify({ selected_barcode: selectedBarcode }),
    },
  )
}

export function candidateBarcode(candidate: ProductCandidate): string {
  return String(candidate.barcode ?? candidate.selected_barcode ?? '').trim()
}

export function candidateName(candidate: ProductCandidate): string {
  return String(
    candidate.name ?? candidate.product_name ?? candidate.title ?? 'Unnamed product',
  ).trim()
}

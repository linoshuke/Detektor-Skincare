import { apiFetch } from '@/shared/services/api'

export interface LlmStatus {
  enabled: boolean
  provider: string
  model: string
  timeout_seconds: number
  daily_limit: number
  daily_used: number
  remaining: number
  usage_date: string
  available: boolean
  key_configured: boolean
  key_source: string | null
  reason: string | null
}

export interface LlmPingResult {
  ok: boolean
  provider: string
  model: string
  latency_ms: number
  response: string | null
  error: string | null
}

export interface LlmModelsResult {
  provider: string
  count: number
  models: string[]
}

export interface LlmCallItem {
  id: string
  check_id: string | null
  provider: string
  model: string
  kind: string
  status: string
  latency_ms: number | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  error: string | null
  created_at: string
}

export interface LlmCallsResult {
  items: LlmCallItem[]
  limit: number
}

export interface AdminUserItem {
  uid: string
  email: string | null
  method: string
  created_at_ms: number | null
  last_sign_in_at_ms: number | null
}

export interface AdminUsersResult {
  items: AdminUserItem[]
  next_page_token: string | null
}

export function getLlmStatus(): Promise<LlmStatus> {
  return apiFetch<LlmStatus>('/api/v1/admin/llm/status')
}

export function pingLlm(): Promise<LlmPingResult> {
  return apiFetch<LlmPingResult>('/api/v1/admin/llm/ping', { method: 'POST' })
}

export function getLlmModels(): Promise<LlmModelsResult> {
  return apiFetch<LlmModelsResult>('/api/v1/admin/llm/models', { method: 'POST' })
}

export function getLlmCalls(limit = 50): Promise<LlmCallsResult> {
  const safeLimit = Math.min(100, Math.max(1, Math.floor(limit)))
  return apiFetch<LlmCallsResult>(`/api/v1/admin/llm/calls?limit=${safeLimit}`)
}

export function getAdminUsers(limit = 50, pageToken?: string): Promise<AdminUsersResult> {
  const safeLimit = Math.min(100, Math.max(1, Math.floor(limit)))
  const params = new URLSearchParams({ limit: String(safeLimit) })
  if (pageToken) params.set('page_token', pageToken)
  return apiFetch<AdminUsersResult>(`/api/v1/admin/users?${params.toString()}`)
}

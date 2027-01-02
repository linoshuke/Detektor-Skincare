/**
 * Chat sessions — /api/v1/chats (U-03, U-09, U-16).
 *
 * Satu sesi = satu ChatSession; satu pesan user = satu Check/Turn (CR-023).
 * Detail session mengembalikan turn ringkas tanpa report; report penuh
 * diambil melalui GET /checks/{turnId} pada Fase 4d-3/4d-4.
 */
import { apiFetch } from '@/shared/services/api'

export type ChatTurnStatus =
  | 'running'
  | 'completed'
  | 'needs_clarification'
  | 'pending_hitl'
  | 'failed'
  | (string & {})

export type ChatTurnSource = 'scanned' | 'searched' | (string & {})

export interface ChatTurn {
  id: string
  session_id: string | null
  context_check_id: string | null
  status: ChatTurnStatus
  source: ChatTurnSource
  query: string
  intents: string[]
  verdict: Record<string, unknown> | null
  missing_data: string[]
  hitl: unknown
  error: string | null
  reply: string
  follow_ups: string[]
  created_at: string | null
  updated_at: string | null
  completed_at: string | null
  report?: Record<string, unknown>
}

export interface ChatSessionSummary {
  id: string
  title: string
  created_at: string | null
  updated_at: string | null
  last_turn?: ChatTurn
}

export interface ChatSessionDetail extends ChatSessionSummary {
  turns: ChatTurn[]
}

export interface ChatListResponse {
  items: ChatSessionSummary[]
  limit: number
  offset: number
  next_offset: number | null
}

export interface ChatTurnResponse {
  session: ChatSessionSummary
  turn: ChatTurn
}

export interface ChatMessagePayload {
  query: string
  user_data?: {
    expiry?: string
    pao?: string
    ingredients_text?: string
  }
}

export function listChatSessions(limit = 20, offset = 0): Promise<ChatListResponse> {
  return apiFetch<ChatListResponse>(`/api/v1/chats?limit=${limit}&offset=${offset}`)
}

export function getChatSession(sessionId: string): Promise<ChatSessionDetail> {
  return apiFetch<ChatSessionDetail>(`/api/v1/chats/${encodeURIComponent(sessionId)}`)
}

export function createChatSession(
  query: string,
  userData?: ChatMessagePayload['user_data'],
): Promise<ChatTurnResponse> {
  const payload: ChatMessagePayload = { query }
  if (userData) payload.user_data = userData
  return apiFetch<ChatTurnResponse>('/api/v1/chats', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function sendChatMessage(
  sessionId: string,
  query: string,
  userData?: ChatMessagePayload['user_data'],
): Promise<ChatTurnResponse> {
  const payload: ChatMessagePayload = { query }
  if (userData) payload.user_data = userData
  return apiFetch<ChatTurnResponse>(
    `/api/v1/chats/${encodeURIComponent(sessionId)}/messages`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteChatSession(sessionId: string): Promise<{
  deleted: { chat_sessions: number; checks: number; check_events: number }
}> {
  return apiFetch(`/api/v1/chats/${encodeURIComponent(sessionId)}`, { method: 'DELETE' })
}

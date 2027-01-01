/**
 * Riwayat sesi chat — GET /api/v1/chats (U-09).
 * Satu sesi = satu ChatSession; turn/check dimuat di Fase 4c.
 */
import { apiFetch } from '@/shared/services/api'

export interface ChatSessionSummary {
  id: string
  title: string
  created_at: string
  updated_at: string
  last_turn?: unknown
}

export interface ChatListResponse {
  items: ChatSessionSummary[]
  limit: number
  offset: number
  next_offset: number | null
}

export async function listChatSessions(limit = 20, offset = 0): Promise<ChatListResponse> {
  return apiFetch<ChatListResponse>(`/api/v1/chats?limit=${limit}&offset=${offset}`)
}

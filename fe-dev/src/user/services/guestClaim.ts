/**
 * Guest history claim — POST /api/v1/auth/guest/claim (CR-018, U-14).
 *
 * Kontrak backend (backend/API.md:70-108):
 * - 200 { claimed: {checks, chat_sessions, ocr_scans}, guest_account_deleted }
 * - 401 "Guest session has already been claimed" -> terminal, signOutGuest
 * - 403 token bukan anonymous / akun belum verifikasi -> terminal
 * - 429 / 5xx / network -> dapat dicoba ulang, sesi guest dipertahankan
 */
import { ApiError, apiFetch } from '@/shared/services/api'

export interface GuestClaimCounts {
  checks: number
  chat_sessions: number
  ocr_scans: number
}

export interface GuestClaimResult {
  claimed: GuestClaimCounts
  guest_account_deleted: boolean
}

export type GuestClaimOutcomeKind =
  | 'synced' // 200 + guest_account_deleted=true
  | 'kept' // 200 + deleted=false (data pindah, akun guest masih ada -> retry penghapusan)
  | 'already-claimed' // 401 terminal
  | 'forbidden' // 403 terminal
  | 'retryable' // 429/5xx/network
  | 'failed' // 4xx lain yang tidak diharapkan

export interface GuestClaimOutcome {
  kind: GuestClaimOutcomeKind
  message: string
  result?: GuestClaimResult
  status?: number
}

export async function claimGuestHistory(guestToken: string): Promise<GuestClaimResult> {
  return apiFetch<GuestClaimResult>('/api/v1/auth/guest/claim', {
    method: 'POST',
    body: JSON.stringify({ guest_token: guestToken }),
  })
}

const CLAIMED_RE = /already been claimed/i

/** Petakan error/respons ke outcome yang dipakai UI untuk keputusan retry/logout. */
export function classifyClaimError(error: unknown): GuestClaimOutcome {
  if (error instanceof ApiError) {
    if (error.status === 401 && CLAIMED_RE.test(error.message)) {
      return { kind: 'already-claimed', message: error.message, status: error.status }
    }
    if (error.status === 403) {
      return { kind: 'forbidden', message: error.message, status: error.status }
    }
    if (error.status === 429 || error.status >= 500) {
      return { kind: 'retryable', message: error.message, status: error.status }
    }
    return { kind: 'failed', message: error.message, status: error.status }
  }
  // TypeError network / fetch gagal tanpa respons -> retryable.
  return {
    kind: 'retryable',
    status: 0,
    message: error instanceof Error ? error.message : 'Network error',
  }
}

/** Klasifikasi respons sukses berdasarkan flag penghapusan akun. */
export function classifyClaimSuccess(result: GuestClaimResult): GuestClaimOutcome {
  return result.guest_account_deleted
    ? { kind: 'synced', message: 'History synced', result }
    : {
        kind: 'kept',
        message: 'History transferred; guest account deletion pending',
        result,
      }
}

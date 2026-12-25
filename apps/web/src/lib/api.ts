import { firebaseAuth } from './firebase'
import { getAuthTokenContext, signOutGuest } from './auth'
import type {
  AdminUsersResponse,
  ChatDetail,
  ChatListResponse,
  ChatTurnResponse,
  Me,
  OcrQuota,
  OcrScanUploadResponse,
} from './types'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number
  readonly detail: string
  readonly retryAfter: number | null

  constructor(
    status: number,
    detail: string,
    retryAfter: number | null,
  ) {
    super(detail)
    this.status = status
    this.detail = detail
    this.retryAfter = retryAfter
  }
}

export type ApiFetchOptions = {
  /** Retry once on 401 and sign out the failing auth session (default: true). */
  authRetry?: boolean
}

const guestInflight = new Set<Promise<unknown>>()

/** Wait for in-flight guest requests to finish before claiming their rows. */
export async function waitForGuestRequests(timeoutMs = 10_000): Promise<void> {
  const pending = [...guestInflight]
  if (pending.length === 0) return
  let timer: ReturnType<typeof setTimeout> | undefined
  const timeout = new Promise<void>((resolve) => {
    timer = setTimeout(resolve, timeoutMs)
  })
  await Promise.race([Promise.allSettled(pending).then(() => undefined), timeout])
  if (timer) clearTimeout(timer)
}

export async function apiFetch<T>(path: string, init: RequestInit = {}, options: ApiFetchOptions = {}) {
  const authRetry = options.authRetry ?? true
  const { isGuest } = await getAuthTokenContext()
  const run = perform<T>(path, init, false, authRetry)
  if (!isGuest) return run
  const tracked = run.finally(() => {
    guestInflight.delete(tracked)
  })
  guestInflight.add(tracked)
  return tracked
}

async function perform<T>(
  path: string,
  init: RequestInit,
  retried: boolean,
  authRetry: boolean,
): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  const { token, isGuest } = await getAuthTokenContext(retried)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })
  const data: unknown = await response.json().catch(() => null)

  if (response.status === 401 && token && !retried && authRetry) {
    return perform<T>(path, init, true, authRetry)
  }

  if (!response.ok) {
    if (response.status === 401 && retried && authRetry) {
      if (isGuest) await signOutGuest()
      else if (firebaseAuth?.currentUser) await firebaseAuth.signOut()
    }
    const detail =
      typeof data === 'object' && data !== null && 'detail' in data
        ? String(data.detail)
        : `API request failed (${response.status})`
    const retryAfter = Number(response.headers.get('Retry-After'))
    throw new ApiError(response.status, detail, Number.isFinite(retryAfter) ? retryAfter : null)
  }

  return data as T
}

export function getMe() {
  return apiFetch<Me>('/api/v1/me')
}

export function getAdminUsers(limit = 50, pageToken?: string | null) {
  const query = new URLSearchParams({ limit: String(limit) })
  if (pageToken) query.set('page_token', pageToken)
  return apiFetch<AdminUsersResponse>(`/api/v1/admin/users?${query}`)
}

export function createChat(query: string) {
  return apiFetch<ChatTurnResponse>('/api/v1/chats', {
    method: 'POST',
    body: JSON.stringify({ query }),
  })
}

export function listChats(limit = 30, offset = 0) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return apiFetch<ChatListResponse>(`/api/v1/chats?${query}`)
}

export function getChat(sessionId: string) {
  return apiFetch<ChatDetail>(`/api/v1/chats/${sessionId}`)
}

export function sendChatMessage(sessionId: string, query: string) {
  return apiFetch<ChatTurnResponse>(`/api/v1/chats/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ query }),
  })
}

export function deleteChat(sessionId: string) {
  return apiFetch<{ deleted: Record<string, number> }>(`/api/v1/chats/${sessionId}`, {
    method: 'DELETE',
  })
}

export function getOcrQuota() {
  return apiFetch<OcrQuota>('/api/v1/checks/ocr-scans/quota')
}

export function uploadOcrScan(image: Blob, filename = 'label.jpg') {
  const form = new FormData()
  form.append('image', image, filename)
  return apiFetch<OcrScanUploadResponse>('/api/v1/checks/ocr-scans', {
    method: 'POST',
    body: form,
  })
}

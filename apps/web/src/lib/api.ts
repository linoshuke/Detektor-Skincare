import { getDevToken } from './auth'
import type { Me } from './types'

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

export async function apiFetch<T>(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  headers.set('Authorization', `Bearer ${getDevToken()}`)

  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })
  const data: unknown = await response.json().catch(() => null)

  if (!response.ok) {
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

import { apiBaseUrl, authMode } from '../lib/env'

/** Token stabil untuk Jalur A (ALLOW_DEV_AUTH=true, ENVIRONMENT=dev). */
export const DEV_AUTH_TOKEN = 'local-dev-token'

type TokenProvider = () => Promise<string | null>

let tokenProvider: TokenProvider = async () =>
  authMode === 'dev' ? DEV_AUTH_TOKEN : null

/**
 * Fase 2 memasang provider Firebase ID token (app utama + app guest) di sini.
 * Selama VITE_AUTH_MODE=dev, bearer token lokal dipakai agar endpoint /api/v1
 * tetap terhubung ke backend nyata tanpa kredensial Firebase.
 */
export function setTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string | null
  readonly requestId: string | null
  readonly retryAfter: number | null

  constructor(
    status: number,
    detail: string,
    code: string | null = null,
    requestId: string | null = null,
    retryAfter: number | null = null,
  ) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.retryAfter = retryAfter
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')

  const token = await tokenProvider()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  if (
    init.body &&
    !(init.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${apiBaseUrl}${path}`, { ...init, headers })
  const payload = (await response.json().catch(() => null)) as
    | { detail?: string; error?: { code?: string; request_id?: string } }
    | null

  if (!response.ok) {
    const retryAfterHeader = response.headers.get('Retry-After')
    const retryAfter = retryAfterHeader ? Number(retryAfterHeader) : null
    throw new ApiError(
      response.status,
      payload?.detail || response.statusText || 'Request failed',
      payload?.error?.code ?? null,
      payload?.error?.request_id ?? response.headers.get('X-Request-ID'),
      Number.isFinite(retryAfter) ? retryAfter : null,
    )
  }

  return payload as T
}

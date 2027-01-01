import { beforeEach, describe, expect, it, vi } from 'vitest'

const apiFetchMock = vi.fn()

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: (...args: unknown[]) => apiFetchMock(...args) }
})

import { ApiError } from '@/shared/services/api'
import {
  claimGuestHistory,
  classifyClaimError,
  classifyClaimSuccess,
} from './guestClaim'

describe('claimGuestHistory (POST /auth/guest/claim)', () => {
  beforeEach(() => apiFetchMock.mockReset())

  it('mengirim guest_token sebagai JSON body ke path yang benar', async () => {
    apiFetchMock.mockResolvedValueOnce({
      claimed: { checks: 2, chat_sessions: 1, ocr_scans: 0 },
      guest_account_deleted: true,
    })
    const result = await claimGuestHistory('guest-id-token')

    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/auth/guest/claim', {
      method: 'POST',
      body: JSON.stringify({ guest_token: 'guest-id-token' }),
    })
    expect(result.guest_account_deleted).toBe(true)
  })
})

describe('classifyClaimSuccess', () => {
  it('deleted=true -> synced', () => {
    expect(classifyClaimSuccess({ claimed: { checks: 0, chat_sessions: 0, ocr_scans: 0 }, guest_account_deleted: true }).kind).toBe('synced')
  })
  it('deleted=false -> kept (retry penghapusan)', () => {
    expect(classifyClaimSuccess({ claimed: { checks: 1, chat_sessions: 0, ocr_scans: 0 }, guest_account_deleted: false }).kind).toBe('kept')
  })
})

describe('classifyClaimError', () => {
  it('401 already claimed -> already-claimed terminal', () => {
    const out = classifyClaimError(new ApiError(401, 'Guest session has already been claimed'))
    expect(out.kind).toBe('already-claimed')
  })
  it('403 -> forbidden terminal', () => {
    expect(classifyClaimError(new ApiError(403, 'Forbidden')).kind).toBe('forbidden')
  })
  it('429 -> retryable', () => {
    expect(classifyClaimError(new ApiError(429, 'Too many')).kind).toBe('retryable')
  })
  it('5xx -> retryable', () => {
    expect(classifyClaimError(new ApiError(503, 'OCR down')).kind).toBe('retryable')
  })
  it('4xx lain -> failed', () => {
    expect(classifyClaimError(new ApiError(422, 'bad token')).kind).toBe('failed')
  })
  it('network TypeError -> retryable', () => {
    expect(classifyClaimError(new TypeError('Failed to fetch')).kind).toBe('retryable')
  })
})

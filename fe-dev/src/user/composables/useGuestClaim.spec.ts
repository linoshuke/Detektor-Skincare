import { describe, expect, it, vi } from 'vitest'
import { useGuestClaim } from './useGuestClaim'
import type { GuestClaimResult } from '../services/guestClaim'

const okDeleted: GuestClaimResult = {
  claimed: { checks: 3, chat_sessions: 2, ocr_scans: 1 },
  guest_account_deleted: true,
}
const okKept: GuestClaimResult = {
  claimed: { checks: 1, chat_sessions: 0, ocr_scans: 0 },
  guest_account_deleted: false,
}

describe('useGuestClaim state machine (02 §3.1.1)', () => {
  it('sukses + akun terhapus -> synced, terminal, attempts=1', async () => {
    const claimer = vi.fn().mockResolvedValue(okDeleted)
    const c = useGuestClaim(claimer)
    const out = await c.claim('tok')
    expect(out.kind).toBe('synced')
    expect(c.status.value).toBe('synced')
    expect(c.isTerminal.value).toBe(true)
    expect(c.canRetry.value).toBe(false)
    expect(c.attempts.value).toBe(1)
  })

  it('deleted=false -> kept + canRetry (data sudah pindah, akun guest dipertahankan)', async () => {
    const c = useGuestClaim(vi.fn().mockResolvedValue(okKept))
    await c.claim('tok')
    expect(c.status.value).toBe('kept')
    expect(c.canRetry.value).toBe(true)
    expect(c.isTerminal.value).toBe(false)
  })

  it('401 claimed -> already-claimed terminal', async () => {
    const { ApiError } = await import('@/shared/services/api')
    const c = useGuestClaim(vi.fn().mockRejectedValue(new ApiError(401, 'Guest session has already been claimed')))
    const out = await c.claim('tok')
    expect(out.kind).toBe('already-claimed')
    expect(c.status.value).toBe('already-claimed')
    expect(c.isTerminal.value).toBe(true)
  })

  it('429/5xx/network -> kept (retryable) dan attempts bertambah', async () => {
    const { ApiError } = await import('@/shared/services/api')
    const c = useGuestClaim(vi.fn().mockRejectedValue(new ApiError(429, 'rate')))
    await c.claim('tok')
    expect(c.status.value).toBe('kept')
    expect(c.canRetry.value).toBe(true)
    expect(c.attempts.value).toBe(1)

    // Retry pada instance dengan claimer gagal lalu sukses.
    const c2 = useGuestClaim(
      vi
        .fn()
        .mockRejectedValueOnce(new ApiError(500, 'x'))
        .mockResolvedValueOnce(okDeleted),
    )
    await c2.claim('tok')
    expect(c2.status.value).toBe('kept')
    await c2.claim('tok')
    expect(c2.status.value).toBe('synced')
    expect(c2.attempts.value).toBe(2)
  })

  it('reset mengembalikan state awal', async () => {
    const c = useGuestClaim(vi.fn().mockResolvedValue(okDeleted))
    await c.claim('tok')
    c.reset()
    expect(c.status.value).toBe('idle')
    expect(c.attempts.value).toBe(0)
    expect(c.result.value).toBeNull()
  })
})

import { ApiError, apiFetch, waitForGuestRequests } from './api'
import { hasGuestSession, signOutGuest } from './auth'
import { firebaseAuth, guestAuth } from './firebase'

export type GuestClaimResult = {
  claimed: {
    checks: number
    chat_sessions: number
    ocr_scans: number
  }
  guest_account_deleted: boolean
}

const TERMINAL_GUEST_ERROR_CODES = new Set([
  'auth/user-not-found',
  'auth/invalid-user-token',
  'auth/user-token-expired',
  'auth/user-disabled',
])

let claimPromise: Promise<GuestClaimResult | null> | null = null

/** Transfer history from the anonymous session to the signed-in account, once per attempt. */
export function claimGuestHistory(): Promise<GuestClaimResult | null> {
  if (!firebaseAuth?.currentUser || !hasGuestSession()) return Promise.resolve(null)
  if (claimPromise) return claimPromise

  claimPromise = (async () => {
    await waitForGuestRequests()
    if (!hasGuestSession()) return null

    let guestToken: string
    try {
      guestToken = await guestAuth!.currentUser!.getIdToken()
    } catch (cause) {
      const code = (cause as { code?: string } | undefined)?.code
      if (code && TERMINAL_GUEST_ERROR_CODES.has(code)) {
        await signOutGuest()
        return null
      }
      throw cause
    }

    try {
      const result = await apiFetch<GuestClaimResult>(
        '/api/v1/auth/guest/claim',
        {
          method: 'POST',
          body: JSON.stringify({ guest_token: guestToken }),
        },
        { authRetry: false },
      )
      if (result.guest_account_deleted) await signOutGuest()
      return result
    } catch (cause) {
      // An invalid/expired guest token can never be claimed; drop the dead session.
      if (cause instanceof ApiError && cause.status === 401) {
        await signOutGuest()
        return null
      }
      throw cause
    }
  })().finally(() => {
    claimPromise = null
  })

  return claimPromise
}

/**
 * State machine klaim riwayat guest (02 §3.1.1).
 *
 * UI memakai `status` untuk menampilkan spinner "Syncing your history…",
 * toast sukses, atau tombol Retry. Keputusan signOutGuest ada di orkestrator
 * (lihat `claimWithAuth`) karena menyentuh AuthService.
 */
import { computed, ref } from 'vue'
import {
  claimGuestHistory,
  classifyClaimError,
  classifyClaimSuccess,
  type GuestClaimOutcome,
  type GuestClaimResult,
} from '../services/guestClaim'

export type GuestClaimStatus =
  | 'idle'
  | 'claiming'
  | 'synced'
  | 'kept'
  | 'already-claimed'
  | 'forbidden'
  | 'failed'

export function useGuestClaim(
  claimer: (token: string) => Promise<GuestClaimResult> = claimGuestHistory,
) {
  const status = ref<GuestClaimStatus>('idle')
  const result = ref<GuestClaimResult | null>(null)
  const outcome = ref<GuestClaimOutcome | null>(null)
  const attempts = ref(0)

  const isClaiming = computed(() => status.value === 'claiming')
  const canRetry = computed(
    () => status.value === 'kept' || status.value === 'failed',
  )
  const isTerminal = computed(
    () =>
      status.value === 'synced' ||
      status.value === 'already-claimed' ||
      status.value === 'forbidden',
  )

  async function claim(guestToken: string): Promise<GuestClaimOutcome> {
    status.value = 'claiming'
    attempts.value += 1
    try {
      const data = await claimer(guestToken)
      result.value = data
      const next = classifyClaimSuccess(data)
      outcome.value = next
      status.value = next.kind === 'synced' ? 'synced' : 'kept'
      return next
    } catch (error) {
      const next = classifyClaimError(error)
      outcome.value = next
      status.value =
        next.kind === 'already-claimed'
          ? 'already-claimed'
          : next.kind === 'forbidden'
            ? 'forbidden'
            : next.kind === 'retryable'
              ? 'kept'
              : 'failed'
      return next
    }
  }

  function reset(): void {
    status.value = 'idle'
    result.value = null
    outcome.value = null
    attempts.value = 0
  }

  return { status, result, outcome, attempts, isClaiming, canRetry, isTerminal, claim, reset }
}

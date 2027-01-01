/**
 * Orkestrasi claim setelah guest upgrade ke akun Google/email (02 §3.1.1).
 * Dipisahkan dari UI agar mudah dipakai di menu akun / halaman login.
 */
import type { AuthService } from '@/shared/auth/types'
import { useGuestClaim } from '../composables/useGuestClaim'

export interface ClaimFlowResult {
  skipped: boolean
  status: ReturnType<typeof useGuestClaim>['status']['value'] | 'no-guest-token'
  claim: ReturnType<typeof useGuestClaim> | null
}

/**
 * Ambil token aplikasi guest, klaim riwayat ke akun yang sedang aktif,
 * dan bersihkan sesi guest pada hasil terminal (synced / already-claimed).
 * Pada hasil `kept` (guest_account_deleted=false) sesi guest DIPERTAHANKAN
 * agar pengguna bisa Retry.
 */
export async function claimGuestAfterUpgrade(
  auth: AuthService,
  claim: ReturnType<typeof useGuestClaim> = useGuestClaim(),
): Promise<ClaimFlowResult> {
  const guestToken = await auth.getGuestAccessToken()
  if (!guestToken) {
    return { skipped: true, status: 'no-guest-token', claim: null }
  }

  const outcome = await claim.claim(guestToken)
  if (outcome.kind === 'synced' || outcome.kind === 'already-claimed') {
    await auth.signOutGuest()
  }
  return { skipped: false, status: claim.status.value, claim }
}

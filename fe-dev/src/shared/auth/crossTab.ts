/**
 * Sinkron logout antar-tab (CR-017).
 *
 * Firebase SDK sebenarnya sudah menyiarkan perubahan auth antar-tab, tetapi
 * Jalur A (dev adapter) tidak memilikinya. Sinyal localStorage `storage`
 * event hanya diterima tab LAIN (bukan tab yang menulis), sehingga tidak ada
 * loop. Tab yang menerima cukup membersihkan state lokal + mengarah ke login.
 */

export const AUTH_LOGOUT_STORAGE_KEY = 'areal:auth:logout-at'

/** Dipanggil tab yang logout; menulis sinyal yang didengar tab lain. */
export function publishLogout(timestamp: number = Date.now()): void {
  try {
    window.localStorage.setItem(AUTH_LOGOUT_STORAGE_KEY, String(timestamp))
  } catch {
    // localStorage bisa tidak tersedia (mode privat/kuota); logout lokal tetap jalan.
  }
}

/**
 * Berlangganan logout dari tab lain. Mengembalikan fungsi unsubscribe.
 * Callback TIDAK dipanggil pada tab yang sama yang menulis sinyal.
 */
export function onRemoteLogout(callback: () => void): () => void {
  if (typeof window === 'undefined') return () => {}
  const handler = (event: StorageEvent): void => {
    if (event.key === AUTH_LOGOUT_STORAGE_KEY && event.newValue !== null) {
      callback()
    }
  }
  window.addEventListener('storage', handler)
  return () => window.removeEventListener('storage', handler)
}

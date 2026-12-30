import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ApiError, apiFetch, setTokenProvider } from '../services/api'
import { loadAuthService, publishLogout } from '../auth'
import type { AuthService, MeResponse } from '../auth/types'

/**
 * Satu sumber kebenaran sesi untuk user DAN admin (CR-016).
 * Role hanya berasal dari GET /api/v1/me (`is_admin`/`is_guest`), bukan pilihan klien.
 */
export const useAuthStore = defineStore('auth', () => {
  let auth: AuthService | null = null

  const me = ref<MeResponse | null>(null)
  const initializing = ref(true)
  const initialized = ref(false)
  const loading = ref(false)
  const error = ref<string | null>(null)

  let initPromise: Promise<void> | null = null

  const isAuthenticated = computed(() => me.value !== null)
  const isAdmin = computed(() => me.value?.is_admin === true)
  const isGuest = computed(() => me.value?.is_guest === true)
  const userEmail = computed<string | null>(() => me.value?.email ?? null)
  const userUid = computed<string | null>(() => me.value?.uid ?? null)

  /**
   * Pastikan AuthService termuat (Firebase di-code-split) dan pasang penyedia
   * token ke api.ts (CR-027). Token diambil per request agar ID token Firebase
   * yang kedaluwarsa otomatis di-refresh SDK.
   */
  async function ensureAuth(): Promise<AuthService> {
    if (!auth) auth = await loadAuthService()
    const service = auth
    setTokenProvider(() => service.getAccessToken())
    return service
  }

  function resetLocal(): void {
    me.value = null
    error.value = null
  }

  /** Ambil profil + role dari backend. 401/403 = sesi tidak valid → bersihkan. */
  async function refreshMe(): Promise<MeResponse | null> {
    try {
      const profile = await apiFetch<MeResponse>('/api/v1/me')
      me.value = profile
      error.value = null
      return profile
    } catch (caught) {
      if (caught instanceof ApiError && (caught.status === 401 || caught.status === 403)) {
        resetLocal()
      } else {
        error.value = caught instanceof Error ? caught.message : 'Gagal memuat sesi.'
      }
      return null
    }
  }

  /** Restorasi sesi awal (Firebase async / dev localStorage). Idempoten. */
  function initialize(): Promise<void> {
    if (initPromise) return initPromise
    initializing.value = true
    initPromise = (async () => {
      try {
        const service = await ensureAuth()
        const user = await service.whenReady()
        if (user) await refreshMe()
      } finally {
        initializing.value = false
        initialized.value = true
      }
    })()
    return initPromise
  }

  async function loginWithGoogle(): Promise<MeResponse | null> {
    loading.value = true
    error.value = null
    try {
      const service = await ensureAuth()
      await service.signInWithGoogle()
      return await refreshMe()
    } finally {
      loading.value = false
    }
  }

  async function loginWithEmail(email: string, password: string): Promise<MeResponse | null> {
    loading.value = true
    error.value = null
    try {
      const service = await ensureAuth()
      await service.signInWithEmail(email, password)
      return await refreshMe()
    } finally {
      loading.value = false
    }
  }

  /** Registrasi + verifikasi email; Firebase sign-out setelah kirim email. */
  async function registerWithEmail(email: string, password: string): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const service = await ensureAuth()
      await service.registerWithEmail(email, password)
      resetLocal()
    } finally {
      loading.value = false
    }
  }

  async function loginAsGuest(): Promise<MeResponse | null> {
    loading.value = true
    error.value = null
    try {
      const service = await ensureAuth()
      await service.signInAsGuest()
      return await refreshMe()
    } finally {
      loading.value = false
    }
  }

  /** Logout lokal + Firebase; siarkan ke tab lain (CR-017). */
  async function logout(options: { broadcast?: boolean } = {}): Promise<void> {
    const service = await ensureAuth()
    await service.signOut().catch(() => {
      // Logout lokal tetap berjalan walau SDK/network gagal.
    })
    resetLocal()
    if (options.broadcast !== false) publishLogout()
  }

  /** Dipanggil saat tab lain menyiarkan logout. */
  function handleRemoteLogout(): void {
    resetLocal()
  }

  return {
    // state
    me,
    initializing,
    initialized,
    loading,
    error,
    // getters
    isAuthenticated,
    isAdmin,
    isGuest,
    userEmail,
    userUid,
    // actions
    initialize,
    refreshMe,
    loginWithGoogle,
    loginWithEmail,
    registerWithEmail,
    loginAsGuest,
    logout,
    resetLocal,
    handleRemoteLogout,
  }
})

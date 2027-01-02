import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
}))

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return { ...actual, apiFetch: mocks.apiFetch }
})

import { ApiError } from '../services/api'
import {
  AUTH_LOGOUT_STORAGE_KEY,
  __setAuthServiceForTests,
  DevAuthService,
} from '../auth'
import { useAuthStore } from './auth'

const guestMe = {
  uid: 'guest-uid',
  email: null,
  email_verified: false,
  is_admin: false,
  is_guest: true,
}
const adminMe = {
  uid: 'admin-uid',
  email: 'admin@example.test',
  email_verified: true,
  is_admin: true,
  is_guest: false,
}
const userMe = {
  uid: 'user-uid',
  email: 'user@example.test',
  email_verified: true,
  is_admin: false,
  is_guest: false,
}

describe('useAuthStore — sesi & role dari /me', () => {
  beforeEach(() => {
    localStorage.clear()
    mocks.apiFetch.mockReset()
    // Service dev baru per tes agar sesi in-memory tidak bocor antar tes.
    __setAuthServiceForTests(new DevAuthService())
    setActivePinia(createPinia())
  })

  it('initialize tanpa sesi dev: selesai tanpa memanggil /me', async () => {
    const auth = useAuthStore()
    expect(auth.initializing).toBe(true)

    await auth.initialize()

    expect(auth.initializing).toBe(false)
    expect(auth.initialized).toBe(true)
    expect(auth.isAuthenticated).toBe(false)
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('loginAsGuest mengambil /me dan menandai is_guest', async () => {
    mocks.apiFetch.mockResolvedValueOnce(guestMe)
    const auth = useAuthStore()

    const me = await auth.loginAsGuest()

    expect(mocks.apiFetch).toHaveBeenCalledWith('/api/v1/me')
    expect(me?.is_guest).toBe(true)
    expect(auth.isGuest).toBe(true)
    expect(auth.isAdmin).toBe(false)
    expect(auth.isAuthenticated).toBe(true)
  })

  it('loginWithGoogle + /me admin menghasilkan isAdmin=true', async () => {
    mocks.apiFetch.mockResolvedValueOnce(adminMe)
    const auth = useAuthStore()

    await auth.loginWithGoogle()

    expect(auth.isAdmin).toBe(true)
    expect(auth.userEmail).toBe('admin@example.test')
  })

  it('login email user biasa menghasilkan isAdmin=false', async () => {
    mocks.apiFetch.mockResolvedValueOnce(userMe)
    const auth = useAuthStore()

    await auth.loginWithEmail('user@example.test', 'secret')

    expect(auth.isAdmin).toBe(false)
    expect(auth.isAuthenticated).toBe(true)
  })

  it('401 dari /me membersihkan sesi (tidak menganggap login)', async () => {
    mocks.apiFetch.mockRejectedValueOnce(new ApiError(401, 'Unauthenticated'))
    const auth = useAuthStore()

    await auth.loginAsGuest()

    expect(auth.me).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
  })

  it('logout membersihkan me, sesi dev, dan menyiarkan sinyal antar-tab', async () => {
    mocks.apiFetch.mockResolvedValueOnce(userMe)
    const auth = useAuthStore()
    await auth.loginAsGuest()
    expect(auth.isAuthenticated).toBe(true)

    await auth.logout()

    expect(auth.me).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
    expect(localStorage.getItem('areal:dev-auth-session')).toBeNull()
    expect(localStorage.getItem(AUTH_LOGOUT_STORAGE_KEY)).not.toBeNull()
  })

  it('initialize idempoten: dua panggilan hanya memicu satu kali /me', async () => {
    // Sediakan sesi dev tersimpan agar initialize memanggil refreshMe().
    localStorage.setItem(
      'areal:dev-auth-session',
      JSON.stringify({ provider: 'guest', email: null }),
    )
    __setAuthServiceForTests(new DevAuthService())
    setActivePinia(createPinia())
    mocks.apiFetch.mockResolvedValue(guestMe)

    const auth = useAuthStore()
    await Promise.all([auth.initialize(), auth.initialize()])

    expect(mocks.apiFetch).toHaveBeenCalledTimes(1)
    expect(auth.isAuthenticated).toBe(true)
  })
})

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: mocks.apiFetch }
})

import { __setAuthServiceForTests, DevAuthService } from '@/shared/auth'
import { router } from './index'

const ADMIN_CHILD_ROUTES = [
  { path: '/admin/products', name: 'admin-products' },
  { path: '/admin/csv', name: 'admin-csv-import' },
  { path: '/admin/reports', name: 'admin-reports' },
  { path: '/admin/requests', name: 'admin-requests' },
] as const

function useDevSession(isAdmin: boolean): void {
  localStorage.setItem(
    'areal:dev-auth-session',
    JSON.stringify({ provider: 'email', email: 'admin@example.test' }),
  )
  __setAuthServiceForTests(new DevAuthService())
  setActivePinia(createPinia())
  mocks.apiFetch.mockResolvedValueOnce({
    uid: isAdmin ? 'a1' : 'u1',
    email: 'admin@example.test',
    email_verified: true,
    is_admin: isAdmin,
    is_guest: false,
  })
}

beforeEach(() => {
  localStorage.clear()
  mocks.apiFetch.mockReset()
  __setAuthServiceForTests(new DevAuthService())
  setActivePinia(createPinia())
})

describe('rute admin 5c–5g — registrasi & guard (02 §2)', () => {
  it('semua rute gap CR-024 terdaftar di bawah /admin dengan meta admin', () => {
    for (const expected of ADMIN_CHILD_ROUTES) {
      const record = router.getRoutes().find((r) => r.name === expected.name)
      expect(record, `rute ${expected.name} tidak terdaftar`).toBeDefined()
      expect(record?.path).toBe(expected.path)
      expect(record?.meta.area).toBe('admin')
      expect(record?.meta.requiresAdmin).toBe(true)
    }
  })

  it('tamu membuka /admin/products → dialihkan ke login dengan redirect', async () => {
    await router.push('/admin/products')
    expect(router.currentRoute.value.name).toBe('admin-login')
    expect(router.currentRoute.value.query.redirect).toBe('/admin/products')
  })

  it('user non-admin membuka /admin/reports → /forbidden', async () => {
    useDevSession(false)
    await router.push('/admin/reports')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('admin membuka /admin/requests → lolos ke halaman permintaan', async () => {
    useDevSession(true)
    await router.push('/admin/requests')
    expect(router.currentRoute.value.name).toBe('admin-requests')
  }, 15000)
})

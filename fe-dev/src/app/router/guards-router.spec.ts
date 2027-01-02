import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: mocks.apiFetch }
})

import { __setAuthServiceForTests, DevAuthService } from '@/shared/auth'
import { registerGuards } from './guards'

const Page = (testId: string) => ({ template: `<div data-page="${testId}">${testId}</div>` })

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'home', component: Page('home'), meta: { area: 'user' } },
  {
    path: '/welcome',
    name: 'welcome',
    component: Page('welcome'),
    meta: { public: true, guestOnly: true, area: 'user' },
  },
  { path: '/forbidden', name: 'forbidden', component: Page('forbidden'), meta: { public: true } },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: Page('admin-login'),
    meta: { public: true, area: 'admin' },
  },
  {
    path: '/admin',
    name: 'admin-dashboard',
    component: Page('admin-dashboard'),
    meta: { area: 'admin', requiresAdmin: true },
  },
]

function freshRouter() {
  const router = createRouter({ history: createMemoryHistory(), routes })
  registerGuards(router)
  return router
}

function useDevSession(me: unknown): void {
  localStorage.setItem(
    'areal:dev-auth-session',
    JSON.stringify({ provider: 'email', email: 'x@example.test' }),
  )
  __setAuthServiceForTests(new DevAuthService())
  setActivePinia(createPinia())
  mocks.apiFetch.mockResolvedValueOnce(me)
}

beforeEach(() => {
  localStorage.clear()
  mocks.apiFetch.mockReset()
  __setAuthServiceForTests(new DevAuthService())
  setActivePinia(createPinia())
})

describe('registerGuards — integrasi router + store (02 §2)', () => {
  it('tamu membuka /admin → dialihkan ke /admin/login', async () => {
    const router = freshRouter()
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-login')
    expect(router.currentRoute.value.query.redirect).toBe('/admin')
  })

  it('tamu membuka / → dialihkan ke /welcome', async () => {
    const router = freshRouter()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('welcome')
  })

  it('user non-admin membuka /admin → /forbidden (tanpa konten admin)', async () => {
    useDevSession({
      uid: 'u1',
      email: 'u@example.test',
      email_verified: true,
      is_admin: false,
      is_guest: false,
    })
    const router = freshRouter()
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('admin membuka /admin → lolos ke dashboard', async () => {
    useDevSession({
      uid: 'a1',
      email: 'a@example.test',
      email_verified: true,
      is_admin: true,
      is_guest: false,
    })
    const router = freshRouter()
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-dashboard')
  })

  it('admin membuka area user / → dialihkan ke dashboard admin', async () => {
    useDevSession({
      uid: 'a1',
      email: 'a@example.test',
      email_verified: true,
      is_admin: true,
      is_guest: false,
    })
    const router = freshRouter()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('admin-dashboard')
  })
})

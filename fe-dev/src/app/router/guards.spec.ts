import { describe, expect, it } from 'vitest'
import { decideRoute, ROUTE_NAMES, type GuardRouteLike } from './guards'

function route(partial: Partial<GuardRouteLike> & { path: string }): GuardRouteLike {
  return { fullPath: partial.path, meta: {}, ...partial }
}

const guest = { isAuthenticated: false, isAdmin: false }
const user = { isAuthenticated: true, isAdmin: false }
const admin = { isAuthenticated: true, isAdmin: true }

describe('decideRoute — urutan sesi → role (02 §2)', () => {
  it('rute publik dapat diakses tanpa sesi', () => {
    expect(decideRoute(route({ path: '/welcome', name: ROUTE_NAMES.welcome, meta: { public: true } }), guest)).toBe(true)
    expect(decideRoute(route({ path: '/forbidden', name: ROUTE_NAMES.forbidden, meta: { public: true } }), guest)).toBe(true)
    expect(decideRoute(route({ path: '/foundation', meta: { public: true } }), guest)).toBe(true)
  })

  it('guestOnly mengalihkan pengguna yang sudah login', () => {
    const welcome = route({ path: '/welcome', name: ROUTE_NAMES.welcome, meta: { public: true, guestOnly: true } })
    expect(decideRoute(welcome, user)).toEqual({ name: ROUTE_NAMES.home })
    expect(decideRoute(welcome, admin)).toEqual({ name: ROUTE_NAMES.adminDashboard })
  })

  it('pengguna tanpa sesi di area user diarahkan ke /welcome dengan redirect', () => {
    const decision = decideRoute(route({ path: '/chat/abc?x=1', fullPath: '/chat/abc?x=1', meta: { area: 'user' } }), guest)
    expect(decision).toEqual({ name: ROUTE_NAMES.welcome, query: { redirect: '/chat/abc?x=1' } })
  })

  it('pengguna tanpa sesi di area admin diarahkan ke /admin/login', () => {
    const decision = decideRoute(route({ path: '/admin', fullPath: '/admin', meta: { area: 'admin', requiresAdmin: true } }), guest)
    expect(decision).toEqual({ name: ROUTE_NAMES.adminLogin, query: { redirect: '/admin' } })
  })

  it('pengguna non-admin yang sudah login dilarang masuk /admin → /forbidden', () => {
    const decision = decideRoute(route({ path: '/admin', name: ROUTE_NAMES.adminDashboard, meta: { area: 'admin', requiresAdmin: true } }), user)
    expect(decision).toEqual({ name: ROUTE_NAMES.forbidden })
  })

  it('admin lolos ke rute panel (keputusan layar ditangani AdminLayout)', () => {
    const decision = decideRoute(route({ path: '/admin', name: ROUTE_NAMES.adminDashboard, meta: { area: 'admin', requiresAdmin: true } }), admin)
    expect(decision).toBe(true)
  })

  it('admin yang membuka area user diarahkan ke dashboard admin', () => {
    expect(decideRoute(route({ path: '/', name: ROUTE_NAMES.home, meta: { area: 'user' } }), admin)).toEqual({
      name: ROUTE_NAMES.adminDashboard,
    })
  })

  it('user biasa lolos di area user', () => {
    expect(decideRoute(route({ path: '/', name: ROUTE_NAMES.home, meta: { area: 'user' } }), user)).toBe(true)
  })

  it('admin login tetap publik dan tidak kena guard role', () => {
    const login = route({ path: '/admin/login', name: ROUTE_NAMES.adminLogin, meta: { public: true, area: 'admin' } })
    expect(decideRoute(login, guest)).toBe(true)
    expect(decideRoute(login, user)).toBe(true)
  })
})

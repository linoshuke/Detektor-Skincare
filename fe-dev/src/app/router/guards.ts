import type { RouteLocationRaw, Router } from 'vue-router'
import { useAuthStore } from '@/shared/stores/auth'
import { useScreenClass } from '@/shared/composables/useScreenClass'

/** Nama rute terpusat agar guard dan tes memakai kontrak yang sama. */
export const ROUTE_NAMES = {
  home: 'home',
  welcome: 'welcome',
  forbidden: 'forbidden',
  adminLogin: 'admin-login',
  adminDashboard: 'admin-dashboard',
  foundation: 'foundation-preview',
} as const

export interface RouteAuthSnapshot {
  isAuthenticated: boolean
  isAdmin: boolean
}

/** Bentuk rute minimal agar logika guard mudah diuji tanpa router sungguhan. */
export interface GuardRouteLike {
  path: string
  name?: string | symbol | null
  fullPath?: string
  meta?: Record<string, unknown>
}

export type GuardDecision = true | RouteLocationRaw

/**
 * Logika guard murni — urutan 02_USER_FLOW.md §2: sesi → role → screen size.
 * Bagian sesi (inisialisasi) dilakukan di `registerGuards`; fungsi ini
 * memutuskan navigasi berdasarkan snapshot status sesi/role.
 *
 * Catatan screen size: untuk rute admin yang lolos role, guard TIDAK
 * mengalihkan ke rute blokir. `AdminLayout` merender `MobileBlockedScreen`
 * secara reaktif sehingga tidak ada request data admin dan state halaman
 * tetap terjaga saat resize (02 §5 edge case).
 */
export function decideRoute(to: GuardRouteLike, auth: RouteAuthSnapshot): GuardDecision {
  const meta = to.meta ?? {}
  const isAdminPath = meta.area === 'admin' || to.path.startsWith('/admin')
  const isAdminLogin = to.name === ROUTE_NAMES.adminLogin
  const isPublic = meta.public === true

  if (isPublic) {
    if (meta.guestOnly === true && auth.isAuthenticated) {
      return auth.isAdmin
        ? { name: ROUTE_NAMES.adminDashboard }
        : { name: ROUTE_NAMES.home }
    }
    return true
  }

  // 1) Sesi: belum login -> halaman masuk sesuai area.
  if (!auth.isAuthenticated) {
    const redirect = to.fullPath ?? to.path
    return isAdminPath
      ? { name: ROUTE_NAMES.adminLogin, query: { redirect } }
      : { name: ROUTE_NAMES.welcome, query: { redirect } }
  }

  // 2) Role: area admin hanya untuk is_admin.
  if (isAdminPath && !isAdminLogin) {
    if (!auth.isAdmin) return { name: ROUTE_NAMES.forbidden }
    // 3) Screen size dievaluasi reaktif oleh AdminLayout + useScreenClass.
    return true
  }

  // Admin tidak memakai sisi user (matriks kemampuan 01 §4): arahkan ke panel.
  if (!isAdminPath && auth.isAdmin) {
    return { name: ROUTE_NAMES.adminDashboard }
  }

  return true
}

/** Daftarkan beforeEach guard pada router aplikasi. */
export function registerGuards(router: Router): void {
  router.beforeEach(async (to) => {
    const auth = useAuthStore()
    const screen = useScreenClass()

    // Pastikan sesi dipulihkan SEBELUM memutuskan agar tidak ada kilasan halaman salah.
    if (!auth.initialized) {
      await auth.initialize()
    }

    const decision = decideRoute(to, auth)
    if (decision !== true) return decision

    const requiresAdminScreen =
      to.meta.requiresAdmin === true ||
      (to.meta.area === 'admin' && to.name !== ROUTE_NAMES.adminLogin)
    if (requiresAdminScreen) screen.sync()

    return true
  })
}

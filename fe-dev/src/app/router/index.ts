/**
 * Router aplikasi — Fase 1.
 *
 * Fase 1 hanya menyediakan satu halaman pratinjau fondasi/token sebagai
 * bukti visual. Rute publik/user/admin lengkap, guard sesi → role → screen
 * size, dan lazy-load admin ditambahkan pada Fase 2, 4, dan 5
 * (lihat docs/fe-dev/02_USER_FLOW.md §1 dan 04_TASK_BUGS_FIX.md).
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'foundation-preview',
    component: () => import('@/app/pages/FoundationPreviewPage.vue'),
    meta: { public: true, foundationPreview: true },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found-fallback',
    redirect: '/',
  },
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

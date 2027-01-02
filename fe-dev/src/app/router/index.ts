/**
 * Router aplikasi — Fase 2: peta rute awal + guard sesi/role/layar.
 *
 * Rute/halaman final user (opener 4a, chat 4c, scan 4d, library 4e) dan admin
 * (login + dashboard 5a/5b, CRUD 5c–5g) ditambahkan pada fase masing-masing.
 * Placeholder di bawah hanya untuk menegakkan guard dan menjaga build tetap jalan.
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { registerGuards, ROUTE_NAMES } from './guards'
import './types'

const routes: RouteRecordRaw[] = [
  // Pratinjau token Fase 1 — tetap publik sebagai alat dev, dipindah dari `/`.
  {
    path: '/foundation',
    name: ROUTE_NAMES.foundation,
    component: () => import('@/app/pages/FoundationPreviewPage.vue'),
    meta: { public: true, title: 'Foundation tokens' },
  },
  // Pratinjau komponen Fase 3 — hanya terdaftar pada build/dev mode development.
  ...(import.meta.env.DEV
    ? ([
        {
          path: '/dev/components',
          name: 'component-preview',
          component: () => import('@/app/pages/ComponentPreviewPage.vue'),
          meta: { public: true, title: 'Component Preview', devOnly: true },
        },
      ] as RouteRecordRaw[])
    : []),

  // ---- User / publik -------------------------------------------------------
  {
    path: '/welcome',
    name: ROUTE_NAMES.welcome,
    component: () => import('@/user/pages/OpenerPage.vue'),
    meta: {
      public: true,
      guestOnly: true,
      area: 'user',
      title: 'Welcome',
    },
  },
  {
    path: '/forbidden',
    name: ROUTE_NAMES.forbidden,
    component: () => import('@/app/pages/ForbiddenPage.vue'),
    meta: { public: true, title: 'Akses ditolak' },
  },
  // ---- User area (responsive shell Fase 4b) --------------------------------
  {
    path: '/',
    component: () => import('@/user/layouts/UserLayout.vue'),
    meta: { area: 'user' },
    children: [
      {
        path: '',
        name: ROUTE_NAMES.home,
        component: () => import('@/user/pages/ChatHomePage.vue'),
        meta: {
          area: 'user',
          title: 'Home',
        },
      },
      {
        path: 'chat/:id',
        name: 'chat-session',
        component: () => import('@/user/pages/ChatSessionPage.vue'),
        meta: {
          area: 'user',
          title: 'Chat',
        },
      },
      {
        path: 'library',
        name: 'library',
        component: () => import('@/user/pages/LibraryPage.vue'),
        meta: {
          area: 'user',
          title: 'Library',
        },
      },
      {
        path: 'favorites',
        name: 'favorites',
        component: () => import('@/user/pages/FavoritesPage.vue'),
        meta: {
          area: 'user',
          title: 'Favorites',
        },
      },
      {
        path: 'settings',
        name: 'settings',
        component: () => import('@/user/pages/SettingsPage.vue'),
        meta: {
          area: 'user',
          title: 'Settings',
        },
      },
    ],
  },
  {
    // Fase 4d akan mengganti halaman handoff ini dengan layar scan full-screen
    // tanpa sidebar (03 §5.2).
    path: '/scan',
    name: 'scan-product',
    component: () => import('@/user/pages/ScanPage.vue'),
    meta: { area: 'user', title: 'Scan product' },
  },

  // ---- Admin ---------------------------------------------------------------
  {
    path: '/admin/login',
    name: ROUTE_NAMES.adminLogin,
    component: () => import('@/admin/pages/AdminLoginPage.vue'),
    meta: {
      public: true,
      guestOnly: true,
      area: 'admin',
      title: 'Masuk Admin',
    },
  },
  {
    // Seluruh modul admin di-lazy load di bawah layout gerbang layar.
    path: '/admin',
    component: () => import('@/admin/layouts/AdminLayout.vue'),
    meta: { area: 'admin', requiresAdmin: true },
    children: [
      {
        path: '',
        name: ROUTE_NAMES.adminDashboard,
        component: () => import('@/admin/pages/AdminDashboardPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Dashboard' },
      },
      {
        path: 'products',
        name: 'admin-products',
        component: () => import('@/admin/pages/AdminProductsPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Data Produk' },
      },
      {
        path: 'csv',
        name: 'admin-csv-import',
        component: () => import('@/admin/pages/AdminCsvImportPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Impor CSV' },
      },
      {
        path: 'reports',
        name: 'admin-reports',
        component: () => import('@/admin/pages/AdminReportsPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Laporan Sistem' },
      },
      {
        path: 'requests',
        name: 'admin-requests',
        component: () => import('@/admin/pages/AdminRequestsPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Permintaan Produk' },
      },
    ],
  },

  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    return savedPosition ?? { top: 0 }
  },
})

registerGuards(router)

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

const PlaceholderPage = () => import('@/app/pages/PlaceholderPage.vue')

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
    component: PlaceholderPage,
    meta: {
      public: true,
      guestOnly: true,
      area: 'user',
      title: 'Welcome',
      placeholderTitle: 'AReal · Opener & Consent (Fase 4a)',
      placeholderBody:
        'Halaman opener, consent bertingkat, login Google/email dan guest dibangun pada Fase 4a. Guard sesi Fase 2 sudah aktif.',
    },
  },
  {
    path: '/forbidden',
    name: ROUTE_NAMES.forbidden,
    component: () => import('@/app/pages/ForbiddenPage.vue'),
    meta: { public: true, title: 'Akses ditolak' },
  },
  {
    path: '/',
    name: ROUTE_NAMES.home,
    component: PlaceholderPage,
    meta: {
      area: 'user',
      title: 'Beranda',
      placeholderTitle: 'Beranda chat (Fase 4c)',
      placeholderBody:
        'Composer, saran pertanyaan, dan alur chat /api/v1/chats dibangun pada Fase 4c. Rute ini kini dilindungi guard sesi.',
    },
  },
  {
    path: '/chat/:id',
    name: 'chat-session',
    component: PlaceholderPage,
    meta: {
      area: 'user',
      title: 'Chat',
      placeholderTitle: 'Percakapan (Fase 4c/4d-4)',
      placeholderBody: 'Detail sesi chat dan komponen percakapan dibangun pada Fase 4.',
    },
  },

  // ---- Admin ---------------------------------------------------------------
  {
    path: '/admin/login',
    name: ROUTE_NAMES.adminLogin,
    component: PlaceholderPage,
    meta: {
      public: true,
      area: 'admin',
      title: 'Masuk Admin',
      placeholderTitle: 'Admin Login (Fase 5a)',
      placeholderBody:
        'Form email+sandi, verifikasi, dan panel brand grad-admin dibangun pada Fase 5a. Guard role & layar Fase 2 sudah siap.',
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
        component: () => import('@/admin/pages/AdminDashboardPlaceholderPage.vue'),
        meta: { area: 'admin', requiresAdmin: true, title: 'Dashboard Admin' },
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

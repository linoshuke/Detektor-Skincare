/**
 * Kerangka mock sementara — HANYA untuk gap CR-024 (CR-027).
 *
 * Aturan keras:
 * - Mock hanya boleh untuk fitur tanpa endpoint backend:
 *   favorites, reports, product_requests, admin_catalog, profile_edit.
 * - Auth, chat, OCR, guest claim, kuota, dan /api/v1/admin/* yang sudah ada
 *   DILARANG di-mock; wajib lewat ../api.ts ke API nyata.
 * - Mock hanya aktif bila isMockEnabled(feature) === true
 *   (VITE_USE_MOCK_DATA=true + VITE_MOCK_FEATURES), dan otomatis throw
 *   pada build produksi (lihat ../../lib/env.ts).
 * - Setiap UI yang memakai data mock wajib menampilkan badge MOCK · CR-024
 *   (MOCK_BADGE_TEXT) dan banner DEMO dari environmentNotice.
 *
 * Fase 1 hanya menyiapkan kerangka + guard; tidak ada data palsu.
 * Implementasi fixture per fitur dilakukan pada fase yang membutuhkan
 * (4e untuk favorites/reports/profile_edit, 4d-5 untuk product_requests,
 * 5c–5g untuk admin_catalog).
 */

import { isMockEnabled, MOCK_BADGE_TEXT, type GapFeature } from '../../lib/env'

export { MOCK_BADGE_TEXT }
export type { GapFeature }

/** Daftar fitur gap yang boleh dimock; satu-satunya sumber kebenaran ada di env.ts. */
export const MOCKABLE_FEATURES: readonly GapFeature[] = [
  'favorites',
  'reports',
  'product_requests',
  'admin_catalog',
  'profile_edit',
] as const

/**
 * Panggil di awal modul/layanan mock. Melempar error bila mock untuk fitur
 * tersebut tidak diaktifkan, supaya tidak ada data palsu yang bocor ke UI.
 */
export function assertMockEnabled(feature: GapFeature): void {
  if (!isMockEnabled(feature)) {
    throw new Error(
      `Mock "${feature}" nonaktif. Set VITE_USE_MOCK_DATA=true dan masukkan ` +
        `fitur ke VITE_MOCK_FEATURES (CR-027), atau gunakan endpoint API nyata.`,
    )
  }
}

/** Penanda seragam untuk seluruh permukaan mock. */
export function mockBadgeLabel(): string {
  return MOCK_BADGE_TEXT
}

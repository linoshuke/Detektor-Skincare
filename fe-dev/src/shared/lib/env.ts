/**
 * Kontrak environment untuk Opsi A (CR-015, CR-027).
 * Semua endpoint yang ada di ../backend/API.md memakai API nyata via env.
 * Mock sementara HANYA diperbolehkan untuk fitur gap CR-024 dan diblokir di produksi.
 */

export type AuthMode = 'firebase' | 'dev'

export type GapFeature =
  | 'favorites'
  | 'reports'
  | 'product_requests'
  | 'admin_catalog'
  | 'profile_edit'

const GAP_FEATURES: readonly GapFeature[] = [
  'favorites',
  'reports',
  'product_requests',
  'admin_catalog',
  'profile_edit',
]

export const MOCK_BADGE_TEXT = 'MOCK · CR-024'

// Menangkap placeholder penuh (`<FIREBASE_PROJECT_ID>`) maupun yang tertanam
// di dalam nilai (`<FIREBASE_PROJECT_ID>.firebaseapp.com` dari .env.example).
const isPlaceholder = (value: string | undefined): boolean =>
  !value || /<[^>]+>/.test(value.trim())

function assertSafeForProduction(enabled: boolean, label: string): void {
  if (import.meta.env.PROD && enabled) {
    throw new Error(`${label} tidak diizinkan pada build produksi`)
  }
}

export const apiBaseUrl: string = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/$/, '')

export const authMode: AuthMode =
  import.meta.env.VITE_AUTH_MODE === 'dev' ? 'dev' : 'firebase'

assertSafeForProduction(authMode === 'dev', 'VITE_AUTH_MODE=dev')

export interface FirebaseWebConfig {
  apiKey: string
  authDomain: string
  projectId: string
  appId: string
}

export const firebaseConfig: FirebaseWebConfig | null = (() => {
  if (authMode === 'dev') return null
  const config: FirebaseWebConfig = {
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY?.trim() || '',
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN?.trim() || '',
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID?.trim() || '',
    appId: import.meta.env.VITE_FIREBASE_APP_ID?.trim() || '',
  }
  const missing = (Object.keys(config) as (keyof FirebaseWebConfig)[]).filter(
    (key) => isPlaceholder(config[key]),
  )
  if (missing.length > 0) {
    throw new Error(
      `Firebase web configuration is incomplete: ${missing.join(', ')}. ` +
        'Isi fe-dev/.env.local dengan nilai asli atau aktifkan emulator ' +
        '(VITE_FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099).',
    )
  }
  return config
})()

export const firebaseEmulatorHost: string =
  import.meta.env.DEV
    ? import.meta.env.VITE_FIREBASE_AUTH_EMULATOR_HOST?.trim() || ''
    : ''

/** Hanya aktif untuk gap CR-024; diblokir di produksi. */
export const useMockData: boolean =
  import.meta.env.VITE_USE_MOCK_DATA === 'true'

assertSafeForProduction(useMockData, 'VITE_USE_MOCK_DATA=true')

const configuredMockFeatures = new Set<GapFeature>(
  (import.meta.env.VITE_MOCK_FEATURES || '')
    .split(',')
    .map((item) => item.trim())
    .filter((item): item is GapFeature =>
      (GAP_FEATURES as readonly string[]).includes(item),
    ),
)

export function isMockEnabled(feature: GapFeature): boolean {
  if (!useMockData) return false
  return (
    configuredMockFeatures.size === 0 || configuredMockFeatures.has(feature)
  )
}

/** Penanda yang wajib tampil pada UI bila memakai env dev atau mock gap. */
export const environmentNotice: string | null =
  authMode === 'dev'
    ? 'DEV AUTH · data lokal'
    : useMockData
      ? 'DEMO · sebagian fitur memakai mock (CR-024)'
      : null

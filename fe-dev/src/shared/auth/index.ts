import { authMode } from '../lib/env'
import { DevAuthService } from './devAuth'
import type { AuthService } from './types'

export type { AuthService, AuthUser, MeResponse, AuthStateListener } from './types'
export { DevAuthService } from './devAuth'
// FirebaseAuthService TIDAK di-re-export statis di sini agar SDK Firebase
// ter-code-split; muat lewat `loadAuthService()` (dynamic import).
export {
  AUTH_LOGOUT_STORAGE_KEY,
  onRemoteLogout,
  publishLogout,
} from './crossTab'

let instance: AuthService | null = null
let instancePromise: Promise<AuthService> | null = null

/**
 * Muat AuthService. Dev adapter dibuat sinkron; Firebase adapter di-code-split
 * lewat dynamic import agar SDK Firebase tidak ikut terunduh pada Jalur A
 * (dan menjaga bundle awal tetap kecil — 01 §7, Fase 6).
 */
export function loadAuthService(): Promise<AuthService> {
  if (instance) return Promise.resolve(instance)

  if (authMode === 'dev') {
    instance = new DevAuthService()
    return Promise.resolve(instance)
  }

  if (!instancePromise) {
    instancePromise = import('./firebaseAuth').then(({ FirebaseAuthService }) => {
      instance = new FirebaseAuthService()
      return instance
    })
  }
  return instancePromise
}

/** Sinkron hanya untuk mode dev / setelah service termuat. Dipakai store. */
export function getAuthService(): AuthService {
  if (instance) return instance
  if (authMode === 'dev') {
    instance = new DevAuthService()
    return instance
  }
  throw new Error('AuthService Firebase belum termuat; gunakan loadAuthService() lebih dulu.')
}

/** Hanya untuk pengujian: suntik/reset singleton. */
export function __setAuthServiceForTests(service: AuthService | null): void {
  instance = service
  instancePromise = service ? Promise.resolve(service) : null
}

import type { AuthMode } from '../lib/env'

export type { AuthMode }

/** Identitas pengguna yang agnostik terhadap provider (Firebase / dev adapter). */
export interface AuthUser {
  uid: string
  email: string | null
  emailVerified: boolean
  isAnonymous: boolean
}

/**
 * Respons `GET /api/v1/me`.
 * Sumber: backend/app/routers/auth.py:22-39 dan docs/fe-dev/05_BACKLOGS.md §3.1.
 * Role SELALU berasal dari respons server, bukan klaim yang dibuat klien.
 */
export interface MeResponse {
  uid: string
  email: string | null
  email_verified: boolean
  is_admin: boolean
  is_guest: boolean
  claims?: Record<string, unknown>
}

export type AuthStateListener = (user: AuthUser | null) => void

/**
 * Satu AuthService untuk semua role (CR-016). Implementasi:
 * - FirebaseAuthService: Firebase JS SDK (Google, email+sandi+verifikasi, guest anon, dua app).
 * - DevAuthService: Jalur A sementara CR-028 (token lokal), hanya untuk development.
 */
export interface AuthService {
  readonly mode: AuthMode
  readonly currentUser: AuthUser | null
  /** Menunggu restorasi sesi awal (Firebase async) dan mengembalikan user aktif. */
  whenReady(): Promise<AuthUser | null>
  /** Berlangganan perubahan user aktif (utama ?? guest). */
  onAuthStateChanged(listener: AuthStateListener): () => void
  /** Token bearer untuk apiFetch (Firebase ID token atau dev token). */
  getAccessToken(): Promise<string | null>
  signInWithGoogle(): Promise<AuthUser>
  signInWithEmail(email: string, password: string): Promise<AuthUser>
  /** Daftar + kirim email verifikasi, lalu sign-out (backend mewajibkan verifikasi). */
  registerWithEmail(email: string, password: string): Promise<AuthUser>
  /** Guest anonymous memakai app Firebase terpisah (persistence terisolasi). */
  signInAsGuest(): Promise<AuthUser>
  signOut(): Promise<void>
  /** ID token aplikasi guest terpisah (untuk POST /auth/guest/claim). */
  getGuestAccessToken(): Promise<string | null>
  /** Hanya keluarkan sesi aplikasi guest (setelah claim terminal). */
  signOutGuest(): Promise<void>
  sendPasswordResetEmail(email: string): Promise<void>
}

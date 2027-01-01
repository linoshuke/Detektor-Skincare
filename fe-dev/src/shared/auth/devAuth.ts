import { DEV_AUTH_TOKEN } from '../services/api'
import type { AuthService, AuthStateListener, AuthUser } from './types'

/**
 * DevAuthService — Jalur A sementara (CR-028).
 *
 * Menyimpan penanda sesi dev di localStorage agar refresh tidak menghapus
 * sesi, dan mengembalikan `local-dev-token` sebagai bearer. Role tetap
 * diambil dari `GET /api/v1/me`; adapter ini TIDAK membuat klaim admin/guest.
 * Perbedaan Google/email/anonymous tidak dapat ditiru Jalur A — pengujian
 * alur guest/Google yang sebenarnya memakai Firebase Emulator (CR-028).
 */

const DEV_SESSION_KEY = 'areal:dev-auth-session'

type DevProvider = 'google' | 'email' | 'guest'

interface DevSession {
  provider: DevProvider
  email: string | null
}

function readSession(): DevSession | null {
  try {
    const raw = window.localStorage.getItem(DEV_SESSION_KEY)
    return raw ? (JSON.parse(raw) as DevSession) : null
  } catch {
    return null
  }
}

function writeSession(session: DevSession | null): void {
  try {
    if (session) window.localStorage.setItem(DEV_SESSION_KEY, JSON.stringify(session))
    else window.localStorage.removeItem(DEV_SESSION_KEY)
  } catch {
    // Abaikan kegagalan penyimpanan; sesi tetap berlaku di memori.
  }
}

function toAuthUser(session: DevSession): AuthUser {
  return {
    // UID klien bersifat penanda; UID otoritatif datang dari /me (hash token backend).
    uid: DEV_AUTH_TOKEN,
    email: session.email,
    emailVerified: true,
    isAnonymous: session.provider === 'guest',
  }
}

export class DevAuthService implements AuthService {
  readonly mode = 'dev' as const

  private session: DevSession | null = readSession()
  private user: AuthUser | null = this.session ? toAuthUser(this.session) : null
  private readonly listeners = new Set<AuthStateListener>()

  get currentUser(): AuthUser | null {
    return this.user
  }

  async whenReady(): Promise<AuthUser | null> {
    return this.user
  }

  onAuthStateChanged(listener: AuthStateListener): () => void {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  async getAccessToken(): Promise<string | null> {
    return this.user ? DEV_AUTH_TOKEN : null
  }

  async signInWithGoogle(): Promise<AuthUser> {
    return this.start({ provider: 'google', email: null })
  }

  async signInWithEmail(email: string, _password: string): Promise<AuthUser> {
    return this.start({ provider: 'email', email })
  }

  async registerWithEmail(email: string, password: string): Promise<AuthUser> {
    // Jalur A tidak punya verifikasi email; pendaftaran dev langsung membuat sesi.
    return this.signInWithEmail(email, password)
  }

  async signInAsGuest(): Promise<AuthUser> {
    return this.start({ provider: 'guest', email: null })
  }

  async signOut(): Promise<void> {
    this.session = null
    this.user = null
    writeSession(null)
    this.emit()
  }

  async getGuestAccessToken(): Promise<string | null> {
    // Jalur A hanya punya satu sesi; token guest dev adalah token lokal yang sama.
    return this.session?.provider === 'guest' ? DEV_AUTH_TOKEN : null
  }

  async signOutGuest(): Promise<void> {
    // Tidak ada aplikasi guest terpisah di Jalur A; jangan hapus sesi akun utama.
    if (this.session?.provider === 'guest') {
      this.session = null
      this.user = null
      writeSession(null)
      this.emit()
    }
  }

  async sendPasswordResetEmail(_email: string): Promise<void> {
    // Tidak ada Firebase pada Jalur A; reset password ditangani Firebase (Fase 5a).
  }

  private start(session: DevSession): AuthUser {
    this.session = session
    this.user = toAuthUser(session)
    writeSession(session)
    this.emit()
    return this.user
  }

  private emit(): void {
    for (const listener of this.listeners) listener(this.user)
  }
}

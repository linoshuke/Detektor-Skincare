import {
  getApp,
  getApps,
  initializeApp,
  type FirebaseApp,
} from 'firebase/app'
import {
  GoogleAuthProvider,
  connectAuthEmulator,
  createUserWithEmailAndPassword,
  getAuth,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInAnonymously,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  type Auth,
  type User,
} from 'firebase/auth'
import { firebaseConfig, firebaseEmulatorHost } from '../lib/env'
import type { AuthService, AuthStateListener, AuthUser } from './types'

/**
 * FirebaseAuthService — CR-016.
 *
 * Dua Firebase app terpisah (pola sama dengan apps/web/src/lib/firebase.ts):
 * app default untuk akun nyata (Google/email) dan app bernama `guest` untuk
 * anonymous, supaya persistence guest tidak hilang saat registrasi/login
 * sebelum proses claim (CR-018, Fase 4b).
 */

const GUEST_APP_NAME = 'guest'

function mapUser(user: User | null): AuthUser | null {
  if (!user) return null
  return {
    uid: user.uid,
    email: user.email,
    emailVerified: user.emailVerified,
    isAnonymous: user.isAnonymous,
  }
}

/** Koneksi emulator hanya sekali per instance Auth (HMR bisa membuat ulang service). */
const emulatorConnected = new WeakSet<Auth>()

function connectEmulatorOnce(auth: Auth, host: string): void {
  if (!host || emulatorConnected.has(auth)) return
  connectAuthEmulator(auth, `http://${host}`, { disableWarnings: true })
  emulatorConnected.add(auth)
}

function resolveApp(name?: string): FirebaseApp {
  if (name) {
    const existing = getApps().find((app) => app.name === name)
    return existing ?? initializeApp(firebaseConfig!, name)
  }
  return getApps().length > 0 ? getApp() : initializeApp(firebaseConfig!)
}

export class FirebaseAuthService implements AuthService {
  readonly mode = 'firebase' as const

  private readonly mainAuth: Auth
  private readonly guestAuth: Auth
  private activeAuth: Auth
  private user: AuthUser | null = null
  private readonly listeners = new Set<AuthStateListener>()

  private mainInitial = false
  private guestInitial = false
  private readySettled = false
  private readonly readyPromise: Promise<AuthUser | null>
  private resolveReady!: (user: AuthUser | null) => void

  constructor() {
    if (!firebaseConfig) {
      // env.ts seharusnya sudah me-throw lebih dulu; ini guard defensif.
      throw new Error('VITE_AUTH_MODE=firebase tetapi konfigurasi Firebase tidak lengkap.')
    }

    this.readyPromise = new Promise<AuthUser | null>((resolve) => {
      this.resolveReady = resolve
    })

    const mainApp = resolveApp()
    const guestApp = resolveApp(GUEST_APP_NAME)
    this.mainAuth = getAuth(mainApp)
    this.guestAuth = getAuth(guestApp)
    this.activeAuth = this.mainAuth

    if (firebaseEmulatorHost && import.meta.env.DEV) {
      connectEmulatorOnce(this.mainAuth, firebaseEmulatorHost)
      connectEmulatorOnce(this.guestAuth, firebaseEmulatorHost)
    }

    onAuthStateChanged(this.mainAuth, () => {
      this.mainInitial = true
      this.sync()
    })
    onAuthStateChanged(this.guestAuth, () => {
      this.guestInitial = true
      this.sync()
    })
  }

  get currentUser(): AuthUser | null {
    return this.user
  }

  whenReady(): Promise<AuthUser | null> {
    return this.readyPromise
  }

  onAuthStateChanged(listener: AuthStateListener): () => void {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  async getAccessToken(): Promise<string | null> {
    const user =
      this.activeAuth.currentUser ??
      this.mainAuth.currentUser ??
      this.guestAuth.currentUser
    return user ? user.getIdToken() : null
  }

  async signInWithGoogle(): Promise<AuthUser> {
    this.activeAuth = this.mainAuth
    const provider = new GoogleAuthProvider()
    const credential = await signInWithPopup(this.mainAuth, provider)
    this.sync()
    return mapUser(credential.user)!
  }

  async signInWithEmail(email: string, password: string): Promise<AuthUser> {
    this.activeAuth = this.mainAuth
    const credential = await signInWithEmailAndPassword(this.mainAuth, email, password)
    this.sync()
    return mapUser(credential.user)!
  }

  async registerWithEmail(email: string, password: string): Promise<AuthUser> {
    this.activeAuth = this.mainAuth
    const credential = await createUserWithEmailAndPassword(this.mainAuth, email, password)
    // Backend mewajibkan email terverifikasi (AUTH_REQUIRE_VERIFIED_EMAIL=true).
    await sendEmailVerification(credential.user)
    const mapped = mapUser(credential.user)!
    // Sesuai FIREBASE_AUTH.md: kirim verifikasi lalu sign-out; user login ulang setelah verifikasi.
    await firebaseSignOut(this.mainAuth)
    this.sync()
    return mapped
  }

  async signInAsGuest(): Promise<AuthUser> {
    const credential = await signInAnonymously(this.guestAuth)
    this.activeAuth = this.guestAuth
    this.sync()
    return mapUser(credential.user)!
  }

  async signOut(): Promise<void> {
    // Putus kedua sesi; kegagalan salah satu tidak boleh menggagalkan logout lokal.
    await Promise.allSettled([
      firebaseSignOut(this.mainAuth),
      firebaseSignOut(this.guestAuth),
    ])
    this.activeAuth = this.mainAuth
    this.sync()
  }

  async getGuestAccessToken(): Promise<string | null> {
    // Aplikasi guest tetap signed-in setelah upgrade ke akun utama (app terpisah).
    return this.guestAuth.currentUser ? this.guestAuth.currentUser.getIdToken() : null
  }

  async signOutGuest(): Promise<void> {
    // Dipanggil setelah claim terminal (akun anonim dihapus backend / 401 claimed).
    if (this.guestAuth.currentUser) {
      await firebaseSignOut(this.guestAuth).catch(() => undefined)
    }
  }

  async sendPasswordResetEmail(email: string): Promise<void> {
    await sendPasswordResetEmail(this.mainAuth, email)
  }

  /** User efektif = akun utama bila ada, jika tidak guest. */
  private sync(): void {
    const mainUser = this.mainAuth.currentUser
    const guestUser = this.guestAuth.currentUser
    const effective = mainUser ?? guestUser
    this.activeAuth = mainUser ? this.mainAuth : this.guestAuth
    this.user = mapUser(effective)

    for (const listener of this.listeners) listener(this.user)

    if (!this.readySettled && this.mainInitial && this.guestInitial) {
      this.readySettled = true
      this.resolveReady(this.user)
    }
  }
}

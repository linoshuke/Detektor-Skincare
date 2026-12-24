import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  createUserWithEmailAndPassword,
  GoogleAuthProvider,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
} from 'firebase/auth'
import { getMe } from '../lib/api'
import { hasGuestSession } from '../lib/auth'
import { firebaseAuth } from '../lib/firebase'
import { claimGuestHistory } from '../lib/guest'
import type { User } from 'firebase/auth'
import type { Me } from '../lib/types'
import { AuthContext, type AuthContextValue, type AuthStatus } from './context'

async function profileOrNull() {
  try {
    return await getMe()
  } catch {
    return null
  }
}

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [profile, setProfile] = useState<Me | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [guestClaimPending, setGuestClaimPending] = useState(false)

  useEffect(() => {
    if (!firebaseAuth) {
      profileOrNull().then((value) => {
        setProfile(value)
        setStatus('authenticated')
      })
      return undefined
    }

    return onAuthStateChanged(firebaseAuth, (nextUser) => {
      setUser(nextUser)
      if (!nextUser) {
        setProfile(null)
        setGuestClaimPending(false)
        setStatus('unauthenticated')
        return
      }

      setStatus('authenticated')
      profileOrNull().then((value) => setProfile(value))
      if (hasGuestSession()) {
        void claimGuestHistory().then(
          (result) => setGuestClaimPending(Boolean(result && !result.guest_account_deleted)),
          () => setGuestClaimPending(true),
        )
      } else {
        setGuestClaimPending(false)
      }
    }, () => {
      setError('Sesi tidak dapat dimuat.')
      setStatus('error')
    })
  }, [])

  async function retryGuestClaim() {
    if (!hasGuestSession()) {
      setGuestClaimPending(false)
      return
    }
    try {
      const result = await claimGuestHistory()
      setGuestClaimPending(Boolean(result && !result.guest_account_deleted))
    } catch {
      setGuestClaimPending(true)
    }
  }

  const value = useMemo<AuthContextValue>(() => ({
    status,
    user,
    profile,
    error,
    guestClaimPending,
    async login(email, password) {
      if (!firebaseAuth) throw new Error('Login Firebase tidak aktif pada mode development.')
      await signInWithEmailAndPassword(firebaseAuth, email, password)
      await retryGuestClaim()
    },
    async loginWithGoogle() {
      if (!firebaseAuth) throw new Error('Login Firebase tidak aktif pada mode development.')
      const provider = new GoogleAuthProvider()
      provider.setCustomParameters({ prompt: 'select_account' })
      await signInWithPopup(firebaseAuth, provider)
      await retryGuestClaim()
    },
    async register(email, password) {
      if (!firebaseAuth) throw new Error('Pendaftaran Firebase tidak aktif pada mode development.')
      const credential = await createUserWithEmailAndPassword(firebaseAuth, email, password)
      try {
        await sendEmailVerification(credential.user)
      } finally {
        await signOut(firebaseAuth)
      }
    },
    async resetPassword(email) {
      if (!firebaseAuth) throw new Error('Reset kata sandi Firebase tidak aktif pada mode development.')
      await sendPasswordResetEmail(firebaseAuth, email)
    },
    async logout() {
      if (firebaseAuth) await signOut(firebaseAuth)
      setProfile(null)
      setStatus('unauthenticated')
    },
    async refreshProfile() {
      if (firebaseAuth?.currentUser) await firebaseAuth.currentUser.getIdToken(true)
      setProfile(await profileOrNull())
    },
    retryGuestClaim,
  }), [error, guestClaimPending, profile, status, user])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

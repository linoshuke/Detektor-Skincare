import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signOut,
} from 'firebase/auth'
import { getMe } from '../lib/api'
import { clearDevToken } from '../lib/auth'
import { firebaseAuth } from '../lib/firebase'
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

  useEffect(() => {
    if (!firebaseAuth) {
      profileOrNull().then((value) => {
        setProfile(value)
        setStatus('authenticated')
      })
      return undefined
    }

    return onAuthStateChanged(firebaseAuth, async (nextUser) => {
      setUser(nextUser)
      setProfile(nextUser ? await profileOrNull() : null)
      setStatus(nextUser ? 'authenticated' : 'unauthenticated')
    }, () => {
      setError('Sesi tidak dapat dimuat.')
      setStatus('error')
    })
  }, [])

  const value = useMemo<AuthContextValue>(() => ({
    status,
    user,
    profile,
    error,
    async login(email, password) {
      if (!firebaseAuth) throw new Error('Login Firebase tidak aktif pada mode development.')
      await signInWithEmailAndPassword(firebaseAuth, email, password)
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
      else clearDevToken()
      setProfile(null)
      setStatus('unauthenticated')
    },
    async refreshProfile() {
      if (firebaseAuth?.currentUser) await firebaseAuth.currentUser.getIdToken(true)
      setProfile(await profileOrNull())
    },
  }), [error, profile, status, user])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}


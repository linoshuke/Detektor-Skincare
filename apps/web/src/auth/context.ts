import { createContext } from 'react'
import type { User } from 'firebase/auth'
import type { Me } from '../lib/types'

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error'

export type AuthContextValue = {
  status: AuthStatus
  user: User | null
  profile: Me | null
  error: string | null
  guestClaimPending: boolean
  login: (email: string, password: string) => Promise<void>
  loginWithGoogle: () => Promise<void>
  register: (email: string, password: string) => Promise<void>
  resetPassword: (email: string) => Promise<void>
  logout: () => Promise<void>
  refreshProfile: () => Promise<void>
  retryGuestClaim: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

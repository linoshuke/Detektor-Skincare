import { signInAnonymously, signOut, type User } from 'firebase/auth'
import { firebaseAuth, guestAuth } from './firebase'

let guestSessionPromise: Promise<User> | null = null

export function hasGuestSession() {
  return Boolean(guestAuth?.currentUser)
}

export async function ensureGuestSession() {
  if (!guestAuth) return null
  if (guestAuth.currentUser) return guestAuth.currentUser
  if (!guestSessionPromise) {
    guestSessionPromise = signInAnonymously(guestAuth)
      .then((credential) => credential.user)
      .finally(() => {
        guestSessionPromise = null
      })
  }
  return guestSessionPromise
}

export async function getAuthTokenContext(forceRefresh = false) {
  if (firebaseAuth?.currentUser) {
    return { token: await firebaseAuth.currentUser.getIdToken(forceRefresh), isGuest: false }
  }
  const guest = await ensureGuestSession()
  return { token: guest ? await guest.getIdToken(forceRefresh) : null, isGuest: Boolean(guest) }
}

export async function getAuthorizationToken(forceRefresh = false) {
  return (await getAuthTokenContext(forceRefresh)).token
}

export async function signOutGuest() {
  if (!guestAuth?.currentUser) return
  await signOut(guestAuth)
  guestSessionPromise = null
}

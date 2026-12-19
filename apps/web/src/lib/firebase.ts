import { getApp, getApps, initializeApp } from 'firebase/app'
import { connectAuthEmulator, getAuth } from 'firebase/auth'

export type AuthMode = 'dev' | 'firebase'

const requestedMode = import.meta.env.VITE_AUTH_MODE
export const authMode: AuthMode = requestedMode === 'dev' ? 'dev' : 'firebase'

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
}

const missingConfig = Object.entries(config)
  .filter(([, value]) => !value)
  .map(([key]) => key)

if (import.meta.env.PROD && authMode === 'dev') {
  throw new Error('VITE_AUTH_MODE=dev is not allowed in production')
}

if (authMode === 'firebase' && missingConfig.length > 0) {
  throw new Error(`Firebase web configuration is incomplete: ${missingConfig.join(', ')}`)
}

export const firebaseAuth = (() => {
  if (authMode !== 'firebase') return null

  const app = getApps().length ? getApp() : initializeApp(config)
  const auth = getAuth(app)
  const emulatorHost = import.meta.env.VITE_FIREBASE_AUTH_EMULATOR_HOST
  if (emulatorHost && import.meta.env.DEV) {
    connectAuthEmulator(auth, `http://${emulatorHost}`, { disableWarnings: true })
  }
  return auth
})()

import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { authErrorMessage } from '../lib/authErrors'
import { authMode } from '../lib/firebase'

type LocationState = { from?: { pathname?: string } }

export default function LoginPage() {
  const { status, login, loginWithGoogle } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const destination = (location.state as LocationState | null)?.from?.pathname || '/'

  if (status === 'authenticated') return <Navigate to={destination} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      await login(String(form.get('email') || ''), String(form.get('password') || ''))
      navigate(destination, { replace: true })
    } catch (cause) {
      setError(authErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function google() {
    setBusy(true)
    setError(null)
    try {
      await loginWithGoogle()
      navigate(destination, { replace: true })
    } catch (cause) {
      setError(authErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit} aria-labelledby="login-title">
        <h1 id="login-title">Masuk</h1>
        {authMode === 'dev' && <p className="auth-hint">Mode development. Token lokal dipakai tanpa login Firebase.</p>}
        {error && <p role="alert" className="auth-error">{error}</p>}
        <label htmlFor="login-email">Email</label>
        <input id="login-email" name="email" type="email" autoComplete="username" autoCapitalize="none" spellCheck={false} required enterKeyHint="next" />
        <label htmlFor="login-password">Kata sandi</label>
        <input id="login-password" name="password" type="password" autoComplete="current-password" required minLength={6} enterKeyHint="done" />
        <button type="submit" disabled={busy}>{busy ? 'Memproses...' : 'Masuk'}</button>
        {authMode === 'firebase' && (
          <button type="button" className="auth-google" onClick={google} disabled={busy}>
            Masuk dengan Google
          </button>
        )}
        <p><Link to="/forgot-password">Lupa kata sandi?</Link></p>
        <p>Belum punya akun? <Link to="/register">Daftar</Link></p>
      </form>
    </main>
  )
}

import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { authErrorMessage } from '../lib/authErrors'

export default function RegisterPage() {
  const { status, register } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (status === 'authenticated') return <Navigate to="/" replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      await register(String(form.get('email') || ''), String(form.get('password') || ''))
      navigate('/', { replace: true })
    } catch (cause) {
      setError(authErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit} aria-labelledby="register-title">
        <h1 id="register-title">Buat akun</h1>
        {error && <p role="alert" className="auth-error">{error}</p>}
        <label htmlFor="register-email">Email</label>
        <input id="register-email" name="email" type="email" autoComplete="username" autoCapitalize="none" spellCheck={false} required enterKeyHint="next" />
        <label htmlFor="register-password">Kata sandi</label>
        <p id="password-hint" className="auth-hint">Minimal 6 karakter.</p>
        <input id="register-password" name="password" type="password" autoComplete="new-password" required minLength={6} aria-describedby="password-hint" enterKeyHint="done" />
        <button type="submit" disabled={busy}>{busy ? 'Memproses...' : 'Buat akun'}</button>
        <p>Sudah punya akun? <Link to="/login">Masuk</Link></p>
      </form>
    </main>
  )
}

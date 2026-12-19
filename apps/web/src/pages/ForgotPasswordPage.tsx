import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { authErrorMessage } from '../lib/authErrors'

export default function ForgotPasswordPage() {
  const { resetPassword } = useAuth()
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const email = String(new FormData(event.currentTarget).get('email') || '')
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await resetPassword(email)
      setMessage('Email reset kata sandi telah dikirim. Periksa inbox dan folder spam.')
    } catch (cause) {
      setError(authErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit} aria-labelledby="forgot-title">
        <h1 id="forgot-title">Reset kata sandi</h1>
        <p className="auth-hint">Masukkan email akun untuk menerima tautan reset.</p>
        {error && <p role="alert" className="auth-error">{error}</p>}
        {message && <p role="status" className="auth-success">{message}</p>}
        <label htmlFor="forgot-email">Email</label>
        <input id="forgot-email" name="email" type="email" autoComplete="username" autoCapitalize="none" spellCheck={false} required enterKeyHint="done" />
        <button type="submit" disabled={busy}>{busy ? 'Mengirim...' : 'Kirim tautan reset'}</button>
        <p><Link to="/login">Kembali ke masuk</Link></p>
      </form>
    </main>
  )
}

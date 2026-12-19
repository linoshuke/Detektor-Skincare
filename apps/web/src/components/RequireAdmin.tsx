import { type ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

export default function RequireAdmin({ children }: { children: ReactNode }) {
  const { status, profile, error, refreshProfile } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <main className="page-message">Memeriksa akses...</main>
  if (status === 'unauthenticated') return <Navigate to="/login" replace state={{ from: location }} />
  if (profile?.is_admin) return <>{children}</>

  return (
    <main className="page-message">
      <h1>{error || !profile ? 'Gagal memeriksa akses' : 'Akses admin diperlukan'}</h1>
      <p>
        {error || !profile
          ? 'Backend tidak dapat dihubungi atau token tidak diterima.'
          : 'Akun ini tidak memiliki claim admin.'}
      </p>
      <p>
        <button type="button" onClick={() => void refreshProfile()}>
          Muat ulang akses
        </button>{' '}
        <Link to="/">Kembali ke halaman user</Link>
      </p>
    </main>
  )
}

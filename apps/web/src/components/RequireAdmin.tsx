import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { getMe } from '../lib/api'

type AccessState = 'loading' | 'denied' | 'error' | 'allowed'

export default function RequireAdmin({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AccessState>('loading')

  useEffect(() => {
    let cancelled = false

    getMe()
      .then((user) => {
        if (!cancelled) setState(user.is_admin ? 'allowed' : 'denied')
      })
      .catch(() => {
        if (!cancelled) setState('error')
      })

    return () => {
      cancelled = true
    }
  }, [])

  if (state === 'loading') return <main className="page-message">Memeriksa akses...</main>
  if (state === 'allowed') return <>{children}</>

  return (
    <main className="page-message">
      <h1>{state === 'denied' ? 'Akses admin diperlukan' : 'Gagal memeriksa akses'}</h1>
      <p>
        {state === 'denied'
          ? 'Token development tidak memiliki hak admin.'
          : 'Backend tidak dapat dihubungi. Periksa VITE_API_BASE_URL dan server API.'}
      </p>
      <p>
        <Link to="/">Kembali ke halaman user</Link>
      </p>
    </main>
  )
}

import { useEffect, useState } from 'react'
import { ApiError, getAdminUsers } from '../lib/api'
import type { AdminUser } from '../lib/types'

const formatTime = (ms: number | null) => (ms ? new Date(ms).toLocaleString('id-ID') : '—')

export default function AdminPage() {
  const [items, setItems] = useState<AdminUser[]>([])
  const [nextToken, setNextToken] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getAdminUsers(50)
      .then((data) => {
        if (!active) return
        setItems(data.items)
        setNextToken(data.next_page_token)
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof ApiError ? err.detail : 'Gagal memuat daftar pengguna')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const loadMore = async () => {
    if (!nextToken) return
    setLoading(true)
    setError(null)
    try {
      const data = await getAdminUsers(50, nextToken)
      setItems((prev) => [...prev, ...data.items])
      setNextToken(data.next_page_token)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Gagal memuat daftar pengguna')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main style={{ padding: 24, fontFamily: 'system-ui, sans-serif', textAlign: 'left' }}>
      <h1>Admin — Pengguna Firebase</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            <th style={{ textAlign: 'left', borderBottom: '1px solid var(--border)', padding: 8 }}>Email / UID</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid var(--border)', padding: 8 }}>Metode Register / Login</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid var(--border)', padding: 8 }}>Dibuat</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid var(--border)', padding: 8 }}>Login terakhir</th>
          </tr>
        </thead>
        <tbody>
          {items.map((user) => (
            <tr key={user.uid}>
              <td style={{ borderBottom: '1px solid var(--border)', padding: 8 }}>
                {user.email ?? '(anonymous)'}
                <br />
                <small>{user.uid}</small>
              </td>
              <td style={{ borderBottom: '1px solid var(--border)', padding: 8 }}>{user.method}</td>
              <td style={{ borderBottom: '1px solid var(--border)', padding: 8 }}>{formatTime(user.created_at_ms)}</td>
              <td style={{ borderBottom: '1px solid var(--border)', padding: 8 }}>
                {formatTime(user.last_sign_in_at_ms)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!loading && items.length === 0 && !error && <p>Belum ada pengguna.</p>}
      {loading && <p>Memuat...</p>}
      {nextToken && (
        <button type="button" disabled={loading} onClick={() => void loadMore()}>
          Muat lebih banyak
        </button>
      )}
    </main>
  )
}

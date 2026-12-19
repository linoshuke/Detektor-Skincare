import { Link } from 'react-router-dom'

export default function AdminPage() {
  return (
    <main style={{ padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <h1>Admin</h1>
      <p>Area admin (placeholder). Akses/otorisasi akan ditegakkan di API.</p>
      <p>
        <Link to="/">Kembali ke halaman user</Link>
      </p>
    </main>
  )
}

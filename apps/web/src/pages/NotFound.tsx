import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <main className="page-message">
      <h1>Halaman tidak ditemukan</h1>
      <p>URL ini tidak tersedia.</p>
      <p>
        <Link to="/">Kembali ke halaman utama</Link>
      </p>
    </main>
  )
}

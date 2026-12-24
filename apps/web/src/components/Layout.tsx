import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

export default function Layout() {
  const { status, profile, user, logout, guestClaimPending, retryGuestClaim } = useAuth()
  const email = user?.email ?? profile?.email

  return (
    <>
      <header className="site-header">
        <nav aria-label="Navigasi utama" className="site-nav">
          <NavLink to="/" end>
            Detektor Skincare
          </NavLink>
          {profile?.is_admin && <NavLink to="/admin">Admin</NavLink>}
          {status === 'authenticated' && email && <span className="auth-email">{email}</span>}
          {status === 'authenticated' ? (
            <button type="button" className="nav-button" onClick={() => void logout()}>
              Keluar
            </button>
          ) : status === 'unauthenticated' ? (
            <NavLink to="/login">Masuk</NavLink>
          ) : null}
        </nav>
      </header>
      {guestClaimPending && (
        <div className="page-message" role="status">
          Riwayat guest belum berhasil dipindahkan ke akun ini.{' '}
          <button type="button" onClick={() => void retryGuestClaim()}>
            Coba lagi
          </button>
        </div>
      )}
      <Outlet />
    </>
  )
}

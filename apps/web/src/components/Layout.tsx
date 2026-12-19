import { NavLink, Outlet } from 'react-router-dom'

export default function Layout() {
  return (
    <>
      <header className="site-header">
        <nav aria-label="Navigasi utama" className="site-nav">
          <NavLink to="/" end>
            Detektor Skincare
          </NavLink>
          <NavLink to="/admin">Admin</NavLink>
        </nav>
      </header>
      <Outlet />
    </>
  )
}

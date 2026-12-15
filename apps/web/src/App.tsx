import { lazy, Suspense } from 'react'

const UserHome = lazy(() => import('./pages/UserHome'))
const AdminPage = lazy(() => import('./pages/AdminPage'))

function normalizePath(pathname: string) {
  if (!pathname) return '/'
  return pathname.length > 1 && pathname.endsWith('/') ? pathname.slice(0, -1) : pathname
}

function App() {
  const path = normalizePath(window.location.pathname)
  const isAdmin = path === '/admin' || path.startsWith('/admin/')

  return (
    <Suspense fallback={<div style={{ padding: 24 }}>Loading...</div>}>
      {isAdmin ? <AdminPage /> : <UserHome />}
    </Suspense>
  )
}

export default App

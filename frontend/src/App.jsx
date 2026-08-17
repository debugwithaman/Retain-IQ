import { useState, useEffect } from 'react'
import { Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom'
import Landing from './pages/Landing.jsx'
import Dashboard from './pages/Dashboard.jsx'
import CustomerProfile from './pages/CustomerProfile.jsx'
import Login from './pages/Login.jsx'

function RequireAuth({ children }) {
  const isAuthed = sessionStorage.getItem('retainiq_auth') === 'true'
  return isAuthed ? children : <Navigate to="/login" replace />
}

function SidebarLink({ targetId, label, onNavigate }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [active, setActive] = useState(false)

  useEffect(() => {
    function onScroll() {
      const el = document.getElementById(targetId)
      if (!el) { setActive(false); return }
      const rect = el.getBoundingClientRect()
      setActive(rect.top <= 140 && rect.bottom > 140)
    }
    window.addEventListener('scroll', onScroll)
    onScroll()
    return () => window.removeEventListener('scroll', onScroll)
  }, [targetId])

  function handleClick(e) {
    e.preventDefault()
    if (location.pathname === '/dashboard') {
      const el = document.getElementById(targetId)
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    } else {
      navigate(`/dashboard#${targetId}`)
    }
    onNavigate?.()
  }

  return (
    <a href={`/dashboard#${targetId}`} onClick={handleClick} className={`nav-link ${active ? 'active' : ''}`}>
      {label}
    </a>
  )
}

function AppShell({ children }) {
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-brand-group">
          <div className="brand topbar-brand">RetainIQ<span className="dot">.</span></div>
          <div className="brand-tag topbar-tag">RETENTION DESK</div>
        </div>
        <button
          className="hamburger-btn"
          onClick={() => setMenuOpen((o) => !o)}
          aria-label="Toggle navigation menu"
          aria-expanded={menuOpen}
        >
          <span /><span /><span />
        </button>
        {menuOpen && (
          <nav className="nav-dropdown">
            <SidebarLink targetId="dashboard-top" label="Dashboard" onNavigate={() => setMenuOpen(false)} />
            <SidebarLink targetId="customer-list-section" label="Customers" onNavigate={() => setMenuOpen(false)} />
          </nav>
        )}
      </header>
      <main className="main">{children}</main>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/dashboard" element={
        <RequireAuth>
          <AppShell><Dashboard /></AppShell>
        </RequireAuth>
      } />
      <Route path="/customers" element={<Navigate to="/dashboard#customer-list-section" replace />} />
      <Route path="/customers/:id" element={
        <RequireAuth>
          <AppShell><CustomerProfile /></AppShell>
        </RequireAuth>
      } />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
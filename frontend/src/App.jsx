import { Routes, Route, NavLink, Navigate } from 'react-router-dom'
import Landing from './pages/Landing.jsx'
import Dashboard from './pages/Dashboard.jsx'
import CustomerProfile from './pages/CustomerProfile.jsx'
import Login from './pages/Login.jsx'

function RequireAuth({ children }) {
  const isAuthed = sessionStorage.getItem('retainiq_auth') === 'true'
  return isAuthed ? children : <Navigate to="/login" replace />
}

function AppShell({ children }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">RetainIQ<span className="dot">.</span></div>
        <div className="brand-tag">RETENTION DESK </div>
        <NavLink to="/dashboard" className={({isActive}) => `nav-link ${isActive ? 'active' : ''}`}>Dashboard</NavLink>
        <NavLink to="/customers" className={({isActive}) => `nav-link ${isActive ? 'active' : ''}`}>Customers</NavLink>
      </aside>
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
      <Route path="/customers" element={
        <RequireAuth>
          <AppShell><Dashboard /></AppShell>
        </RequireAuth>
      } />
      <Route path="/customers/:id" element={
        <RequireAuth>
          <AppShell><CustomerProfile /></AppShell>
        </RequireAuth>
      } />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
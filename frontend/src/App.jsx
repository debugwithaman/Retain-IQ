import { Routes, Route, NavLink, Navigate } from 'react-router-dom'
import Dashboard from './pages/Dashboard.jsx'
import CustomerProfile from './pages/CustomerProfile.jsx'
import Login from './pages/Login.jsx'

function RequireAuth({ children }) {
  const isAuthed = sessionStorage.getItem('retainiq_auth') === 'true'
  return isAuthed ? children : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/*" element={
        <RequireAuth>
          <div className="app-shell">
            <aside className="sidebar">
              <div className="brand">RetainIQ<span className="dot">.</span></div>
              <div className="brand-tag">RETENTION DESK </div>
              <NavLink to="/dashboard" className={({isActive}) => `nav-link ${isActive ? 'active' : ''}`}>Dashboard</NavLink>
              <NavLink to="/customers" className={({isActive}) => `nav-link ${isActive ? 'active' : ''}`}>Customers</NavLink>
            </aside>
            <main className="main">
              <Routes>
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/customers" element={<Dashboard />} />
                <Route path="/customers/:id" element={<CustomerProfile />} />
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </main>
          </div>
        </RequireAuth>
      } />
    </Routes>
  )
}
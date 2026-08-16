import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'

export default function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  function handleSubmit(e) {
    e.preventDefault()
    setLoading(true)
    setError('')
    api.login(username, password)
      .then(() => {
        sessionStorage.setItem('retainiq_auth', 'true')
        navigate('/dashboard')
      })
      .catch(() => {
        setError('Invalid username or password')
        setLoading(false)
      })
  }

  const symbols = ['₹', '$', '€', '%', '₹', '$', '₹', '%', '€', '₹']

  return (
    <div className="login-shell">
      <div className="login-bg-grid" />
      <div className="login-bg-symbols">
        {symbols.map((s, i) => (
          <span
            key={i}
            style={{
              top: `${(i * 37) % 100}%`,
              left: `${(i * 53) % 100}%`,
              fontSize: `${28 + (i % 4) * 18}px`,
              transform: `rotate(${(i % 5) * 6 - 12}deg)`,
            }}
          >
            {s}
          </span>
        ))}
      </div>

      <div className="login-card-wrap">
        <form onSubmit={handleSubmit} className="login-card">
          <div className="brand" style={{ color: 'var(--ink)', marginBottom: 2 }}>
            RetainIQ<span className="dot">.</span>
          </div>
          <div className="login-eyebrow" style={{ marginBottom: 24 }}>
            Retention Desk Login
          </div>
          <input
            className="search-input"
            style={{ width: '100%', marginBottom: 12 }}
            placeholder="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <input
            className="search-input"
            style={{ width: '100%', marginBottom: 12 }}
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error && (
            <div style={{ color: 'var(--risk-high)', fontSize: 13, marginBottom: 10 }}>
              {error}
            </div>
          )}
          <button className="log-btn" style={{ width: '100%' }} disabled={loading}>
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </div>
    </div>
  )
}
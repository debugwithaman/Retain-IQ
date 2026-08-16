import { useNavigate } from 'react-router-dom'

export default function Landing() {
  const navigate = useNavigate()
  const symbols = ['₹', '$', '€', '%', '₹', '$', '₹', '%', '€', '₹', '%', '$']

  return (
    <div className="login-shell">
      <div className="login-bg-grid" />
      <div className="login-bg-symbols">
        {symbols.map((s, i) => (
          <span
            key={i}
            style={{
              top: `${(i * 31) % 100}%`,
              left: `${(i * 47) % 100}%`,
              fontSize: `${26 + (i % 4) * 20}px`,
              transform: `rotate(${(i % 5) * 6 - 12}deg)`,
            }}
          >
            {s}
          </span>
        ))}
      </div>

      <div className="landing-content">
        <div className="landing-brand">
          RetainIQ<span className="dot">.</span>
        </div>
        <div className="landing-tagline">
          Know who's leaving. Know why. Know what to do.
        </div>
        <div className="landing-sub">
          AI-powered customer retention intelligence for banking —
          churn prediction, explainability, and grounded next-best-action
          recommendations in one dashboard.
        </div>
        <button className="landing-login-btn" onClick={() => navigate('/login')}>
          Login to Dashboard
        </button>
      </div>
    </div>
  )
}

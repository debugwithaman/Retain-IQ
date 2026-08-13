import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'

function formatCurrency(v) {
  if (v == null) return '—'
  return '₹' + Number(v).toLocaleString('en-IN', { maximumFractionDigits: 0 })
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null)
  const [customers, setCustomers] = useState([])
  const [riskFilter, setRiskFilter] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    api.dashboardSummary().then(setSummary).catch(console.error)
  }, [])

  useEffect(() => {
    setLoading(true)
    const params = { limit: 25 }
    if (riskFilter) params.risk_tier = riskFilter
    if (search) params.search = search
    api.listCustomers(params).then((data) => { setCustomers(data); setLoading(false) }).catch(console.error)
  }, [riskFilter, search])

  return (
    <div>
      <h1 className="page-title">Retention Overview</h1>
      <p className="page-sub">Portfolio-wide churn risk, updated from the latest model run.</p>

      {summary && (
        <div className="kpi-row">
          <div className="kpi-card">
            <div className="kpi-label">Total Customers</div>
            <div className="kpi-value">{summary.total_customers.toLocaleString()}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">High Risk</div>
            <div className="kpi-value" style={{ color: 'var(--risk-high)' }}>{summary.risk_distribution.HIGH.toLocaleString()}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Balance at Risk</div>
            <div className="kpi-value">{formatCurrency(summary.estimated_balance_at_risk)}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Model ROC-AUC</div>
            <div className="kpi-value">{summary.model_metrics?.xgboost?.roc_auc ?? '—'}</div>
          </div>
        </div>
      )}

      {summary && (
        <div className="card">
          <div className="card-title">Segments</div>
          <table>
            <thead>
              <tr><th>Segment</th><th>Customers</th><th>Churn Rate</th><th>Balance Trend</th><th>Complaints (avg)</th></tr>
            </thead>
            <tbody>
              {Object.entries(summary.segment_profiles)
                .sort((a, b) => b[1].churn_rate - a[1].churn_rate)
                .map(([name, p]) => (
                <tr key={name}>
                  <td><span className="segment-tag">{name}</span></td>
                  <td className="mono">{p.size}</td>
                  <td className="mono" style={{ color: p.churn_rate > 0.3 ? 'var(--risk-high)' : 'var(--ink)' }}>
                    {(p.churn_rate * 100).toFixed(1)}%
                  </td>
                  <td className="mono">{p.balance_trend_pct > 0 ? '+' : ''}{p.balance_trend_pct}%</td>
                  <td className="mono">{p.complaints_90d}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="card">
        <div className="card-title">Customer Search</div>
        <div className="filter-row">
          <input
            className="search-input"
            placeholder="Search by ID or name…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {['', 'HIGH', 'MEDIUM', 'LOW'].map((r) => (
            <button
              key={r}
              className={`pill-btn ${riskFilter === r ? 'active' : ''}`}
              onClick={() => setRiskFilter(r)}
            >
              {r || 'All risk'}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="loading">Loading customers…</div>
        ) : (
          <table>
            <thead>
              <tr><th>Customer</th><th>Segment</th><th>Products</th><th>City Tier</th><th>Risk</th><th>Probability</th></tr>
            </thead>
            <tbody>
              {customers.map((c) => (
                <tr key={c.customer_id} className="row-link" onClick={() => navigate(`/customers/${c.customer_id}`)}>
                  <td>
                    <div style={{ fontWeight: 500 }}>{c.name}</div>
                    <div className="mono" style={{ fontSize: 11, color: 'var(--slate)' }}>{c.customer_id}</div>
                  </td>
                  <td><span className="segment-tag">{c.segment}</span></td>
                  <td className="mono">{c.products_held}</td>
                  <td>{c.city_tier}</td>
                  <td><span className={`badge badge-${c.risk_tier}`}>{c.risk_tier}</span></td>
                  <td className="mono">{(c.churn_probability * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from 'recharts'
import { api } from '../api.js'

const COLORS = {
  high: '#C2410C',
  med: '#B45309',
  low: '#0F766E',
  ink: '#12172B',
  slate: '#64748B',
  tier1: '#0F766E',
  tier2: '#B45309',
  tier3: '#C2410C',
  age: '#1D4ED8',      // professional blue for the age chart
}

function formatCurrency(v) {
  if (v == null) return '—'
  return '₹' + Number(v).toLocaleString('en-IN', { maximumFractionDigits: 0 })
}

function RiskDonut({ distribution }) {
  const data = [
    { name: 'High', value: distribution.HIGH, color: COLORS.high },
    { name: 'Medium', value: distribution.MEDIUM, color: COLORS.med },
    { name: 'Low', value: distribution.LOW, color: COLORS.low },
  ]
  const total = data.reduce((s, d) => s + d.value, 0)
  return (
    <div>
      <ResponsiveContainer width="100%" height={220}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
            {data.map((d, i) => <Cell key={i} fill={d.color} />)}
          </Pie>
          <Tooltip formatter={(v, n) => [`${v} customers (${((v / total) * 100).toFixed(1)}%)`, n]} />
        </PieChart>
      </ResponsiveContainer>
      <div className="chart-legend">
        {data.map((d) => (
          <div className="chart-legend-item" key={d.name}>
            <span className="chart-legend-dot" style={{ background: d.color }} />
            {d.name} · {d.value}
          </div>
        ))}
      </div>
    </div>
  )
}

function SegmentBarChart({ profiles }) {
  const data = Object.entries(profiles)
    .map(([name, p]) => ({ name: name.length > 14 ? name.slice(0, 13) + '…' : name, churnRate: +(p.churn_rate * 100).toFixed(1), size: p.size }))
    .sort((a, b) => b.churnRate - a.churnRate)
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E3E6EC" horizontal={false} />
        <XAxis type="number" tick={{ fontSize: 11 }} unit="%" />
        <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
        <Tooltip formatter={(v) => `${v}% churn rate`} />
        <Bar dataKey="churnRate" radius={[0, 4, 4, 0]}>
          {data.map((d, i) => <Cell key={i} fill={d.churnRate > 30 ? COLORS.high : d.churnRate > 15 ? COLORS.med : COLORS.low} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

function AgeBarChart({ ageData }) {
  const data = ageData.map((a) => ({ ...a, churnPct: +(a.churn_rate * 100).toFixed(1) }))
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: -10 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E3E6EC" vertical={false} />
        <XAxis dataKey="age_group" tick={{ fontSize: 11 }} />
        <YAxis tick={{ fontSize: 11 }} unit="%" />
        <Tooltip formatter={(v, n) => n === 'churnPct' ? [`${v}%`, 'Churn rate'] : v} />
        <Bar dataKey="churnPct" fill={COLORS.age} radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

function TierBarChart({ tierData }) {
  const data = tierData.map((t) => ({ name: t.city_tier, riskPct: t.high_risk_pct, total: t.total_customers }))
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: -10 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E3E6EC" vertical={false} />
        <XAxis dataKey="name" tick={{ fontSize: 11 }} />
        <YAxis tick={{ fontSize: 11 }} unit="%" />
        <Tooltip formatter={(v, n) => n === 'riskPct' ? [`${v}% high-risk`, 'Risk share'] : v} />
        <Bar dataKey="riskPct" fill={COLORS.low} radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null)
  const [ageData, setAgeData] = useState(null)
  const [cityData, setCityData] = useState(null)
  const [customers, setCustomers] = useState([])
  const [riskFilter, setRiskFilter] = useState('')
  const [search, setSearch] = useState('')
  const [cityFilter, setCityFilter] = useState('')
  const [segmentFilter, setSegmentFilter] = useState('')
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()
  const location = useLocation()

  useEffect(() => {
    const hash = location.hash.replace('#', '')
    if (!hash) return
    const timer = setTimeout(() => {
      const el = document.getElementById(hash)
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }, 80)
    return () => clearTimeout(timer)
  }, [location.hash])

  useEffect(() => {
    api.dashboardSummary().then(setSummary).catch(console.error)
    api.ageAnalysis().then(setAgeData).catch(console.error)
    api.cityAnalysis().then(setCityData).catch(console.error)
  }, [])

  useEffect(() => {
    setLoading(true)
    const params = { limit: 25 }
    if (riskFilter) params.risk_tier = riskFilter
    if (search) params.search = search
    if (cityFilter) params.city = cityFilter
    if (segmentFilter) params.segment = segmentFilter
    api.listCustomers(params).then((data) => {
      setCustomers(data.results)
      setTotalCount(data.total)
      setLoading(false)
    }).catch(console.error)
  }, [riskFilter, search, cityFilter, segmentFilter])

  return (
    <div id="dashboard-top">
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

      <div className="chart-row">
        {summary && (
          <div className="card chart-card">
            <div className="card-title">Risk Distribution</div>
            <RiskDonut distribution={summary.risk_distribution} />
          </div>
        )}
        {summary && (
          <div className="card chart-card">
            <div className="card-title">Churn Rate by Segment</div>
            <SegmentBarChart profiles={summary.segment_profiles} />
          </div>
        )}
      </div>

      <div className="chart-row">
        {ageData && (
          <div className="card chart-card">
            <div className="card-title">Churn Rate by Age Group</div>
            <AgeBarChart ageData={ageData} />
          </div>
        )}
        {cityData && (
          <div className="card chart-card">
            <div className="card-title">High-Risk Share by City Tier</div>
            <div className="chart-title">
              Tier1 = metros (Mumbai, Bengaluru, Delhi…) · Tier2 = large cities · Tier3 = smaller towns
            </div>
            <TierBarChart tierData={cityData.by_tier} />
          </div>
        )}
      </div>

      {cityData && (
        <div className="card">
          <div className="card-title">City-Level Risk Breakdown</div>
          <table>
            <thead>
              <tr><th>City</th><th>Tier</th><th>Customers</th><th>High Risk</th><th>High-Risk %</th></tr>
            </thead>
            <tbody>
              {cityData.by_city.map((c) => (
                <tr key={c.city}>
                  <td>{c.city}</td>
                  <td><span className="segment-tag">{c.city_tier}</span></td>
                  <td className="mono">{c.total_customers}</td>
                  <td className="mono">{c.high_risk_count}</td>
                  <td className="mono" style={{ color: c.high_risk_pct > 22 ? 'var(--risk-high)' : 'var(--ink)' }}>
                    {c.high_risk_pct}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="card" id="customer-list-section">
        <div className="card-title">
          Customer Search {totalCount > 0 && <span style={{ color: 'var(--slate)', fontWeight: 400 }}>· {totalCount} matching</span>}
        </div>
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
          <select className="search-input" value={cityFilter} onChange={(e) => setCityFilter(e.target.value)}>
            <option value="">All Cities</option>
            {cityData && [...new Set(cityData.by_city.map((c) => c.city))].sort().map((city) => (
              <option key={city} value={city}>{city}</option>
            ))}
          </select>
          <select className="search-input" value={segmentFilter} onChange={(e) => setSegmentFilter(e.target.value)}>
            <option value="">All Segments</option>
            {summary && Object.keys(summary.segment_profiles).map((seg) => (
              <option key={seg} value={seg}>{seg}</option>
            ))}
          </select>
        </div>

        {loading ? (
          <div className="loading">Loading customers…</div>
        ) : (
          <table>
            <thead>
              <tr><th>Customer</th><th>Segment</th><th>Products</th><th>City</th><th>Risk</th><th>Probability</th></tr>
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
                  <td>{c.city} <span style={{ color: 'var(--slate)', fontSize: 11 }}>({c.city_tier})</span></td>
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
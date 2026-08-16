import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  RadialBarChart, RadialBar, PieChart, Pie, Cell, ResponsiveContainer, Tooltip,
} from 'recharts'
import { api } from '../api.js'

function riskColor(tier) {
  if (tier === 'HIGH') return 'var(--risk-high)'
  if (tier === 'MEDIUM') return 'var(--risk-med)'
  return 'var(--risk-low)'
}

function riskHex(tier) {
  if (tier === 'HIGH') return '#C2410C'
  if (tier === 'MEDIUM') return '#B45309'
  return '#0F766E'
}

function ProbabilityGauge({ probability, tier }) {
  const pct = Math.round(probability * 100)
  const data = [{ name: 'risk', value: pct, fill: riskHex(tier) }]
  return (
    <div className="gauge-wrap">
      <ResponsiveContainer width={140} height={140}>
        <RadialBarChart
          innerRadius="70%" outerRadius="100%" data={data}
          startAngle={90} endAngle={-270} barSize={14}
        >
          <RadialBar dataKey="value" cornerRadius={8} background={{ fill: '#E3E6EC' }} max={100} />
        </RadialBarChart>
      </ResponsiveContainer>
      <div style={{ marginTop: -96, fontFamily: 'var(--font-mono)', fontSize: 24, fontWeight: 500, color: riskHex(tier) }}>
        {pct}%
      </div>
      <div className="gauge-label" style={{ marginTop: 48 }}>churn probability</div>
    </div>
  )
}

function ShapSplitDonut({ reasons }) {
  const up = reasons.filter((r) => r.direction === 'increases_risk').reduce((s, r) => s + Math.abs(r.shap_value), 0)
  const down = reasons.filter((r) => r.direction === 'decreases_risk').reduce((s, r) => s + Math.abs(r.shap_value), 0)
  const data = [
    { name: 'Increases risk', value: up, color: '#C2410C' },
    { name: 'Decreases risk', value: down, color: '#0F766E' },
  ].filter((d) => d.value > 0)
  if (data.length === 0) return null
  return (
    <div className="gauge-wrap">
      <ResponsiveContainer width={110} height={110}>
        <PieChart>
          <Pie data={data} dataKey="value" innerRadius={32} outerRadius={50} paddingAngle={3}>
            {data.map((d, i) => <Cell key={i} fill={d.color} />)}
          </Pie>
          <Tooltip formatter={(v, n) => [v.toFixed(2), n]} />
        </PieChart>
      </ResponsiveContainer>
      <div className="gauge-label">SHAP contribution split</div>
    </div>
  )
}

export default function CustomerProfile() {
  const { id } = useParams()
  const [customer, setCustomer] = useState(null)
  const [reasons, setReasons] = useState(null)
  const [recommendation, setRecommendation] = useState(null)
  const [interventions, setInterventions] = useState([])
  const [recLoading, setRecLoading] = useState(false)
  const [logging, setLogging] = useState(false)

  useEffect(() => {
    api.getCustomer(id).then(setCustomer).catch(console.error)
    api.explainCustomer(id).then((d) => setReasons(d.reasons)).catch(console.error)
    api.listInterventions(id).then(setInterventions).catch(console.error)
  }, [id])

  function generateRecommendation() {
    setRecLoading(true)
    api.recommend(id).then((d) => { setRecommendation(d); setRecLoading(false) }).catch((e) => { console.error(e); setRecLoading(false) })
  }

  function logIntervention() {
    setLogging(true)
    api.createIntervention({
      customer_id: id,
      action_taken: recommendation?.recommendation?.action || 'Manual outreach',
      notes: `Offer: ${recommendation?.recommendation?.offer || 'n/a'}`,
    }).then((created) => {
      setInterventions((prev) => [created, ...prev])
      setLogging(false)
    }).catch((e) => { console.error(e); setLogging(false) })
  }

  if (!customer) return <div className="loading">Loading customer…</div>

  const maxAbsShap = reasons ? Math.max(...reasons.map((r) => Math.abs(r.shap_value))) : 1

  return (
    <div>
      <Link to="/customers" className="back-link">← Back to customer search</Link>

      <div className="profile-header">
        <div>
          <h1 className="profile-name">{customer.name}</h1>
          <div className="profile-id">{customer.customer_id} · {customer.city} ({customer.city_tier}) · RM {customer.relationship_manager_id} · {customer.tenure_months}mo tenure</div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <span className={`badge badge-${customer.risk_tier}`} style={{ fontSize: 13, padding: '5px 12px' }}>{customer.risk_tier} RISK</span>
          <ProbabilityGauge probability={customer.churn_probability} tier={customer.risk_tier} />
        </div>
      </div>

      <div className="grid-2">
        <div>
          <div className="card">
            <div className="card-title">Why this customer is at risk</div>
            {reasons ? (
              <div style={{ display: 'flex', gap: 20 }}>
                <div style={{ flex: 1 }}>
                  {reasons.map((r) => (
                    <div className="reason-bar-row" key={r.feature}>
                      <div className="reason-label">{r.description}</div>
                      <div className="reason-track">
                        <div
                          className={`reason-fill ${r.direction === 'increases_risk' ? 'up' : 'down'}`}
                          style={{ width: `${(Math.abs(r.shap_value) / maxAbsShap) * 100}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
                <ShapSplitDonut reasons={reasons} />
              </div>
            ) : <div className="loading">Loading SHAP explanation…</div>}
          </div>

          <div className="card">
            <div className="card-title">Customer Snapshot</div>
            <div className="stat-grid">
              <div className="stat-item"><div className="stat-label">Avg Balance (3m)</div><div className="stat-value">₹{customer.avg_balance_3m.toLocaleString('en-IN', {maximumFractionDigits:0})}</div></div>
              <div className="stat-item"><div className="stat-label">Balance Trend</div><div className="stat-value">{customer.balance_trend_pct.toFixed(1)}%</div></div>
              <div className="stat-item"><div className="stat-label">Txn Count (3m)</div><div className="stat-value">{customer.txn_count_3m}</div></div>
              <div className="stat-item"><div className="stat-label">Txn Trend</div><div className="stat-value">{customer.txn_trend_pct.toFixed(1)}%</div></div>
              <div className="stat-item"><div className="stat-label">Complaints (90d)</div><div className="stat-value">{customer.complaints_90d}</div></div>
              <div className="stat-item"><div className="stat-label">Days Since Last Txn</div><div className="stat-value">{customer.days_since_last_txn}</div></div>
              <div className="stat-item"><div className="stat-label">Digital Logins (30d)</div><div className="stat-value">{customer.digital_logins_30d}</div></div>
              <div className="stat-item"><div className="stat-label">Credit Utilization</div><div className="stat-value">{customer.credit_card_util_pct}%</div></div>
              <div className="stat-item"><div className="stat-label">Loan EMI Ratio</div><div className="stat-value">{customer.loan_emi_ratio}</div></div>
            </div>
          </div>
        </div>

        <div>
          <div className="card">
            <div className="card-title">Segment</div>
            <span className="segment-tag" style={{ fontSize: 14 }}>{customer.segment}</span>
          </div>

          <div className="card">
            <div className="card-title">Next-Best-Action</div>
            {!recommendation ? (
              <button className="log-btn" onClick={generateRecommendation} disabled={recLoading}>
                {recLoading ? 'Generating…' : 'Generate Recommendation'}
              </button>
            ) : (
              <div>
                <div className="action-box">
                  <span className="action-priority">PRIORITY {recommendation.recommendation.priority}</span>
                  <p className="action-text">{recommendation.recommendation.action}</p>
                  <p className="offer-text">{recommendation.recommendation.offer} · via {recommendation.recommendation.channel}</p>

                  {recommendation.ai_narrative && (
                    <>
                      <p style={{ fontSize: 13.5, marginTop: 12 }}>{recommendation.ai_narrative.narrative}</p>
                      <ul className="talking-points">
                        {recommendation.ai_narrative.talking_points.map((tp, i) => <li key={i}>{tp}</li>)}
                      </ul>
                      {recommendation.ai_narrative.source && (
                        <div className="source-chip">
                          Source: {recommendation.ai_narrative.source.doc} — {recommendation.ai_narrative.source.title}
                        </div>
                      )}
                    </>
                  )}
                </div>
                <button className="log-btn" onClick={logIntervention} disabled={logging}>
                  {logging ? 'Logging…' : 'Log Intervention'}
                </button>
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-title">Intervention History</div>
            {interventions.length === 0 ? (
              <div className="loading">No interventions logged yet.</div>
            ) : interventions.map((iv) => (
              <div className="intervention-item" key={iv.id}>
                <div className="status-tag">{iv.status}</div>
                <div>{iv.action_taken}</div>
                {iv.notes && <div style={{ color: 'var(--slate)', fontSize: 12 }}>{iv.notes}</div>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

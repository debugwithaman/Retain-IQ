const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function get(path) {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) throw new Error(`API error ${res.status} on ${path}`)
  return res.json()
}

async function post(path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API error ${res.status} on ${path}`)
  return res.json()
}

async function patch(path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API error ${res.status} on ${path}`)
  return res.json()
}

export const api = {
  dashboardSummary: () => get('/dashboard/summary'),
  ageAnalysis: () => get('/dashboard/age-analysis'),
  cityAnalysis: () => get('/dashboard/city-analysis'),
  listCustomers: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return get(`/customers${qs ? '?' + qs : ''}`)
  },
  getCustomer: (id) => get(`/customers/${id}`),
  explainCustomer: (id) => get(`/customers/${id}/explain`),
  segmentCustomer: (id) => get(`/customers/${id}/segment`),
  login: (username, password) =>
    post('/auth/login', { username, password }),
  recommend: (id) => get(`/customers/${id}/recommend`),
  listInterventions: (customerId) => get(`/interventions?customer_id=${customerId}`),
  createIntervention: (payload) => post('/interventions', payload),
  updateIntervention: (id, payload) => patch(`/interventions/${id}`, payload),
}

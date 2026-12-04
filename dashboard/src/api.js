const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8080'
const demo = typeof __CHAOSARENA_DEMO__ === 'undefined' ? null : __CHAOSARENA_DEMO__
export const demoMode = Boolean(demo)

async function request(path, options = {}) {
  if (demo) {
    if (options.method) throw new Error('This portfolio demo uses recorded evidence.')
    const endpoint = path.split('?')[0]
    if (endpoint.startsWith('/gate/history/')) {
      const detail = demo.details[endpoint.split('/').at(-1)]
      if (detail) return detail
      const error = new Error('Detailed evidence was not retained for this decision.')
      error.status = 404
      throw error
    }
    return demo.responses[endpoint]
  }

  const response = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!response.ok) {
    const payload = response.headers.get('content-type')?.includes('application/json')
      ? await response.json().catch(() => null)
      : null
    const detail = typeof payload?.detail === 'string'
      ? payload.detail
      : `Request failed (${response.status}).`
    const error = new Error(detail)
    error.status = response.status
    throw error
  }
  return response.json()
}

export const getHealth = () => request('/health')
export const getLabStatus = () => request('/lab/status')
export const getLastGate = () => request('/gate/last')
export const getHistory = (limit = 10) => request(`/gate/history?limit=${limit}`)
export const getHistoryDetail = (id, signal) => request(`/gate/history/${encodeURIComponent(id)}`, { signal })
export const getReport = () => request('/report/latest')
export const getRlPolicy = () => request('/rl/policy')
export const getEvidence = () => request('/evidence')
export const pairedRecoveryTrialsUrl = demo
  ? `data:application/x-ndjson;charset=utf-8,${encodeURIComponent(demo.pairedTrials)}`
  : `${BASE}/evidence/paired-recovery/trials`
export const getAiReasoning = () => request('/ai/reasoning')

export const evaluate = (payload) =>
  request('/gate/evaluate', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

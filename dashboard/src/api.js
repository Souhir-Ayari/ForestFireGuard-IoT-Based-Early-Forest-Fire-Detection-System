const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function request(path, options) {
  const res = await fetch(`${API_URL}${path}`, options)
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({}))
    throw new Error(typeof detail === 'string' ? detail : `${res.status} ${res.statusText}`)
  }
  return res.json()
}

function get(path, params = {}) {
  const query = new URLSearchParams(params).toString()
  return request(`${path}${query ? `?${query}` : ''}`)
}

const send = (method, path, body) =>
  request(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

const forDevice = (deviceId) => (deviceId ? { device_id: deviceId } : {})

export const fetchHealth = () => get('/api/health')
export const fetchDevices = () => get('/api/devices')
export const fetchMeasurements = (deviceId, limit = 60) =>
  get('/api/measurements', { limit, ...forDevice(deviceId) })
export const fetchAlerts = (deviceId, limit = 20) =>
  get('/api/alerts', { limit, ...forDevice(deviceId) })
export const fetchHistory = (deviceId, period) =>
  get(`/api/devices/${encodeURIComponent(deviceId)}/history`, { period })

export const updateAlert = (alertId, changes) =>
  send('PATCH', `/api/alerts/${encodeURIComponent(alertId)}`, changes)
export const sendCommand = (deviceId, command, value) =>
  send('POST', `/api/devices/${encodeURIComponent(deviceId)}/commands`, { command, value })

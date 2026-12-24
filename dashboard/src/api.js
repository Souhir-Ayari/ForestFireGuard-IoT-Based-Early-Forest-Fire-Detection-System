const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function get(path, params = {}) {
  const query = new URLSearchParams(params).toString()
  const res = await fetch(`${API_URL}${path}${query ? `?${query}` : ''}`)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

const forDevice = (deviceId) => (deviceId ? { device_id: deviceId } : {})

export const fetchHealth = () => get('/api/health')
export const fetchDevices = () => get('/api/devices')
export const fetchMeasurements = (deviceId, limit = 60) =>
  get('/api/measurements', { limit, ...forDevice(deviceId) })
export const fetchAlerts = (deviceId, limit = 20) =>
  get('/api/alerts', { limit, ...forDevice(deviceId) })
export const fetchHistory = (deviceId, period) =>
  get(`/api/devices/${encodeURIComponent(deviceId)}/history`, { period })

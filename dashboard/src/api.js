const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// Fonction qui donne le jeton de l'utilisateur connecté (voir auth.js)
let getToken = null
export const setTokenProvider = (provider) => {
  getToken = provider
}

async function request(path, options = {}) {
  const token = await getToken?.()
  const headers = { ...options.headers, ...(token && { Authorization: `Bearer ${token}` }) }
  const res = await fetch(`${API_URL}${path}`, { ...options, headers })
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

export const fetchAuthConfig = () => get('/api/auth/config')
export const fetchMe = () => get('/api/me')
export const fetchWeather = (deviceId) => get(`/api/devices/${encodeURIComponent(deviceId)}/weather`)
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
export const updateDevice = (deviceId, changes) =>
  send('PUT', `/api/devices/${encodeURIComponent(deviceId)}`, changes)
export const fetchAccounts = () => get('/api/users')
export const updateRole = (uid, role) => send('PUT', `/api/users/${encodeURIComponent(uid)}/role`, { role })
export const analysePhoto = (deviceId, file) =>
  request(`/api/devices/${encodeURIComponent(deviceId)}/photo`, {
    method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file,
  })
export const fetchSpread = (deviceId, windFrom) =>
  get(`/api/devices/${encodeURIComponent(deviceId)}/spread`, windFrom === '' ? {} : { wind_from: windFrom })

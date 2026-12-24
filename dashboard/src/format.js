export const isOffline = (device) => device.status === 'hors ligne'

export const deviceUrl = (id) => `/capteurs/${encodeURIComponent(id)}`

export function lastSeenText(iso) {
  if (!iso) return 'jamais vu'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(iso)) / 1000))
  if (seconds < 60) return `vu il y a ${seconds} s`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `vu il y a ${minutes} min`
  const hours = Math.floor(minutes / 60)
  if (hours < 48) return `vu il y a ${hours} h`
  return `vu il y a ${Math.floor(hours / 24)} j`
}

// Aujourd'hui : l'heure suffit. Sinon on ajoute la date.
export function timeText(iso) {
  const d = new Date(iso)
  return d.toDateString() === new Date().toDateString()
    ? d.toLocaleTimeString('fr-FR')
    : d.toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

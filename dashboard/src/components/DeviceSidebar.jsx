import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { fetchAlerts, fetchMeasurements } from '../api'
import { deviceUrl, isOffline, lastSeenText } from '../format'
import usePolling from '../hooks/usePolling'
import AlertsList from './AlertsList'
import MeasurementsChart from './MeasurementsChart'
import RiskBadge from './RiskBadge'

// Barre latérale de la carte : toutes les informations du capteur cliqué, en direct
export default function DeviceSidebar({ device, names, onClose }) {
  const { data: measurements } = usePolling(() => fetchMeasurements(device.id, 30), 2000, device.id)
  const { data: alerts } = usePolling(() => fetchAlerts(device.id, 3), 2000, device.id)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const m = device.last_measurement
  const offline = isOffline(device)
  const values = m && [
    ['🌡️ Température', `${m.temperature} °C`],
    ['💧 Humidité', `${m.humidity} %`],
    ['💨 Fumée / gaz', `${m.smoke} %`],
    ['🌬️ Vent', `${m.wind} km/h`],
    ['🔥 Flamme', m.flame ? 'détectée' : 'aucune'],
  ]

  return (
    <aside className="sidebar" aria-label={`Informations : ${device.name}`}>
      <div className="sidebar-head">
        <h3>{device.name}</h3>
        <button type="button" onClick={onClose} aria-label="Fermer">✕</button>
      </div>
      <p className="sidebar-status">
        {m && !offline ? (
          <RiskBadge level={m.risk.level} label={`risque ${m.risk.label}`} />
        ) : (
          <span className="badge risk-offline">{device.status}</span>
        )}
        <span className="muted">{lastSeenText(device.last_seen)}</span>
      </p>
      {m?.risk.reasons.length > 0 && (
        <p className="muted">{offline && 'Dernier risque connu : '}{m.risk.reasons.join(' · ')}</p>
      )}

      <h4>{offline ? 'Dernières mesures reçues' : 'Mesures en direct'}</h4>
      {values ? (
        <dl className={`sidebar-values ${offline ? 'cards-offline' : ''}`}>
          {values.map(([label, value]) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      ) : (
        <p className="empty">Aucune mesure reçue.</p>
      )}

      <h4>Emplacement</h4>
      <dl className="sidebar-values">
        <div><dt>📍 GPS</dt><dd>{device.lat.toFixed(4)}, {device.lng.toFixed(4)}</dd></div>
        <div><dt>🌲 Zone</dt><dd>{device.zone ?? '—'}</dd></div>
        <div><dt>Identifiant</dt><dd>{device.id}</dd></div>
      </dl>

      <h4>Évolution</h4>
      <MeasurementsChart measurements={measurements ?? []} height={200} />

      <h4>Dernières alertes</h4>
      <AlertsList alerts={alerts ?? []} names={names} />

      <Link className="sidebar-link" to={deviceUrl(device.id)}>Voir l'historique complet →</Link>
    </aside>
  )
}

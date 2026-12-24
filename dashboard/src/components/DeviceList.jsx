import RiskBadge from './RiskBadge'

const RISK_CLASSES = ['device-low', 'device-medium', 'device-high']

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

export default function DeviceList({ devices, selectedId, onSelect }) {
  if (devices.length === 0) {
    return <p className="empty">Aucun capteur : lance Wokwi ou un simulateur.</p>
  }

  return (
    <div className="devices">
      {devices.map((d) => {
        const offline = d.status === 'hors ligne'
        const m = d.last_measurement
        const color = offline || !m ? 'device-offline' : RISK_CLASSES[m.risk.level]
        return (
          <button
            key={d.id}
            type="button"
            className={`device ${color}`}
            aria-pressed={d.id === selectedId}
            onClick={() => onSelect(d.id)}
          >
            <span className="device-head">
              <strong>{d.name}</strong>
              {offline || !m ? (
                <span className="badge risk-offline">{offline ? 'hors ligne' : d.status}</span>
              ) : (
                <RiskBadge level={m.risk.level} label={m.risk.label} />
              )}
            </span>
            <span className="muted">
              {d.configured ? `Zone ${d.zone ?? '—'}` : 'Fiche à configurer'} · {d.id}
            </span>
            <span className="muted">
              {d.status === 'maintenance' && '🔧 maintenance · '}
              {lastSeenText(d.last_seen)}
              {offline && m?.risk.level > 0 && ` · dernier risque : ${m.risk.label}`}
            </span>
          </button>
        )
      })}
    </div>
  )
}

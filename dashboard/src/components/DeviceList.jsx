import { Link } from 'react-router-dom'
import { deviceUrl, isOffline, lastSeenText } from '../format'
import RiskBadge from './RiskBadge'

const RISK_CLASSES = ['device-low', 'device-medium', 'device-high']

export default function DeviceList({ devices }) {
  if (devices.length === 0) {
    return <p className="empty">Aucun capteur : lance Wokwi ou un simulateur.</p>
  }

  return (
    <div className="devices">
      {devices.map((d) => {
        const offline = isOffline(d)
        const m = d.last_measurement
        const color = offline || !m ? 'device-offline' : RISK_CLASSES[m.risk.level]
        return (
          <Link key={d.id} to={deviceUrl(d.id)} className={`device ${color}`}>
            <span className="device-head">
              <strong>{d.name}</strong>
              {offline || !m ? (
                <span className="badge risk-offline">{d.status}</span>
              ) : (
                <RiskBadge level={m.risk.level} label={m.risk.label} />
              )}
            </span>
            {m && (
              <span className="device-values">
                {m.temperature} °C · {m.humidity} % · fumée {m.smoke} % {m.flame && '· 🔥'}
              </span>
            )}
            {d.insight?.warning && (
              <span className="ai-line">🔮 Risque {d.insight.warning.label} prévu dans {d.insight.warning.minutes} min</span>
            )}
            {d.insight?.anomaly && <span className="ai-line">🕵️ Inhabituel : {d.insight.anomaly}</span>}
            <span className="muted">
              {d.configured ? `Zone ${d.zone ?? '—'}` : 'Fiche à configurer'} · {d.id}
            </span>
            <span className="muted">
              {d.status === 'maintenance' && '🔧 maintenance · '}
              {lastSeenText(d.last_seen)}
              {offline && m?.risk.level > 0 && ` · dernier risque : ${m.risk.label}`}
            </span>
          </Link>
        )
      })}
    </div>
  )
}

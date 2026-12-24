import { timeText } from '../format'
import RiskBadge from './RiskBadge'

export default function AlertsList({ alerts, names, tall = false }) {
  if (alerts.length === 0) return <p className="empty">Aucune alerte ✅</p>

  return (
    <ul className={`alerts ${tall ? 'alerts-tall' : ''}`}>
      {alerts.map((a) => (
        <li key={a.id} className="alert">
          <div className="alert-head">
            {a.type === 'hors_ligne' ? (
              <span className="badge risk-offline">{a.label}</span>
            ) : (
              <RiskBadge level={a.level} label={a.label} />
            )}
            <span className="muted">{timeText(a.timestamp)} · {names[a.device_id] ?? a.device_id}</span>
          </div>
          <p>{a.message}</p>
        </li>
      ))}
    </ul>
  )
}

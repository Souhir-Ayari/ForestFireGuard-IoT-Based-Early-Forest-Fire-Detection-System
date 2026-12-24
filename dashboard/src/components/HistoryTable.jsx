import { timeText } from '../format'
import RiskBadge from './RiskBadge'

export default function HistoryTable({ measurements, names }) {
  if (measurements.length === 0) return <p className="empty">Aucune mesure.</p>

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Heure</th>
            <th>Capteur</th>
            <th>Temp. (°C)</th>
            <th>Humidité (%)</th>
            <th>Fumée (%)</th>
            <th>Flamme</th>
            <th>Vent (km/h)</th>
            <th>Risque</th>
          </tr>
        </thead>
        <tbody>
          {measurements.map((m) => (
            <tr key={m.id}>
              <td>{timeText(m.timestamp)}</td>
              <td>{names[m.device_id] ?? m.device_id}</td>
              <td>{m.temperature}</td>
              <td>{m.humidity}</td>
              <td>{m.smoke}</td>
              <td>{m.flame ? '🔥 oui' : 'non'}</td>
              <td>{m.wind}</td>
              <td><RiskBadge level={m.risk.level} label={m.risk.label} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

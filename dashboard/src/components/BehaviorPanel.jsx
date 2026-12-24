import { fetchWeather } from '../api'
import { isOffline, timeText } from '../format'
import usePolling from '../hooks/usePolling'

const gapText = (value, unit) => (value == null ? '—' : `${value > 0 ? '+' : ''}${value.toFixed(1)} ${unit}`)

// Compare le capteur à la météo réelle du même endroit
export default function BehaviorPanel({ device }) {
  const { data: weather, error } = usePolling(() => fetchWeather(device.id), 5000, device.id)
  const latest = device.last_measurement

  return (
    <section className="panel devices-panel">
      <h2>🕵️ Comportement du capteur</h2>
      {!weather ? (
        <p className="muted">{error ?? 'Chargement…'}</p>
      ) : (
        <>
          {isOffline(device) ? (
            <p className="muted">Capteur hors ligne : pas de comparaison.</p>
          ) : weather.anomaly ? (
            <p role="status" className="ai-message risk-high">⚠️ Comportement anormal : {weather.anomaly}</p>
          ) : (
            <p role="status" className="ai-message risk-low">✅ Comportement normal : proche de la météo réelle</p>
          )}
          <table className="weather">
            <thead><tr><th /><th>Mesuré par le capteur</th><th>Réel (météo)</th><th>Écart</th></tr></thead>
            <tbody>
              <tr>
                <th>Température</th>
                <td>{latest ? `${latest.temperature} °C` : '—'}</td>
                <td>{weather.temperature} °C</td>
                <td>{gapText(weather.temperature_gap, '°C')}</td>
              </tr>
              <tr>
                <th>Humidité</th>
                <td>{latest ? `${latest.humidity} %` : '—'}</td>
                <td>{weather.humidity} %</td>
                <td>{gapText(weather.humidity_gap, '%')}</td>
              </tr>
              <tr>
                <th>Vent</th>
                <td>{latest ? `${latest.wind} km/h` : '—'}</td>
                <td>{weather.wind} km/h</td>
                <td className="muted">non comparé</td>
              </tr>
            </tbody>
          </table>
          {weather.anomaly && <p className="muted">Capteur en panne ou mal placé, ou bien un feu à proximité : à vérifier sur place.</p>}
          <p className="muted">
            Anormal à partir de 15 °C ou 40 % d'écart. Source : {weather.source}, météo de {timeText(weather.fetched_at)}
          </p>
        </>
      )}
    </section>
  )
}

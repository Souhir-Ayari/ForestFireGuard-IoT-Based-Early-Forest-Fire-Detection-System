import { fetchWeather } from '../api'
import { timeText } from '../format'
import usePolling from '../hooks/usePolling'

const signed = (value) => `${value > 0 ? '+' : ''}${value.toFixed(1)}`

export default function WeatherPanel({ device }) {
  const { data: weather, error } = usePolling(() => fetchWeather(device.id), 5000, device.id)
  const latest = device.last_measurement
  const gap = weather?.temperature_gap
  const gapClass = weather?.abnormal_heat ? 'risk-high' : Math.abs(gap) > 7 ? 'risk-medium' : 'risk-low'

  return (
    <section className="panel devices-panel">
      <h2>Capteur vs météo officielle</h2>
      {!weather ? (
        <p className="muted">{error ?? 'Chargement…'}</p>
      ) : (
        <>
          <table className="weather">
            <thead><tr><th /><th>Capteur</th><th>Météo</th></tr></thead>
            <tbody>
              <tr>
                <th>Température</th>
                <td>{latest ? `${latest.temperature} °C` : '—'}</td>
                <td>{weather.temperature} °C</td>
              </tr>
              <tr>
                <th>Humidité</th>
                <td>{latest ? `${latest.humidity} %` : '—'}</td>
                <td>{weather.humidity} %</td>
              </tr>
              <tr>
                <th>Vent</th>
                <td>{latest ? `${latest.wind} km/h` : '—'}</td>
                <td>{weather.wind} km/h</td>
              </tr>
            </tbody>
          </table>
          <p className="weather-gap" role="status">
            {gap == null ? (
              <span className="muted">Capteur hors ligne : pas de comparaison.</span>
            ) : (
              <>
                Écart de température : <span className={`badge ${gapClass}`}>{signed(gap)} °C</span>
                {weather.abnormal_heat && <strong> ⚠️ Chaleur locale anormale</strong>}
              </>
            )}
          </p>
          <p className="muted">Source : {weather.source}, météo de {timeText(weather.fetched_at)}</p>
        </>
      )}
    </section>
  )
}

import { useEffect, useState } from 'react'
import { fetchAlerts, fetchDevices, fetchHealth, fetchMeasurements } from './api'
import DeviceList from './components/DeviceList'
import StatCard from './components/StatCard'
import RiskBadge from './components/RiskBadge'
import MeasurementsChart from './components/MeasurementsChart'
import AlertsList from './components/AlertsList'
import HistoryTable from './components/HistoryTable'

const REFRESH_MS = 2000

// Capteur affiché à l'ouverture : en ligne d'abord, puis le plus à risque, puis le plus récent
function defaultDevice(devices) {
  const score = (d) => [d.status === 'hors ligne' ? 0 : 1, d.last_measurement?.risk.level ?? -1]
  return [...devices].sort((a, b) => {
    const [onlineA, riskA] = score(a)
    const [onlineB, riskB] = score(b)
    return onlineB - onlineA || riskB - riskA || (b.last_seen ?? '').localeCompare(a.last_seen ?? '')
  })[0]
}

export default function App() {
  const [health, setHealth] = useState(null)
  const [devices, setDevices] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [measurements, setMeasurements] = useState([])
  const [alerts, setAlerts] = useState([])
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true
    async function refresh() {
      try {
        const [h, d, a] = await Promise.all([fetchHealth(), fetchDevices(), fetchAlerts()])
        const id = selectedId ?? defaultDevice(d)?.id
        const m = id ? await fetchMeasurements(id) : []
        if (!active) return
        setHealth(h)
        setDevices(d)
        if (id) setSelectedId(id)
        setMeasurements(m)
        setAlerts(a)
        setError(null)
      } catch (e) {
        if (active) setError(`Serveur injoignable (${e.message})`)
      }
    }
    refresh()
    const id = setInterval(refresh, REFRESH_MS)
    return () => {
      active = false
      clearInterval(id)
    }
  }, [selectedId])

  const selected = devices.find((d) => d.id === selectedId)
  // Pendant un changement de capteur, on n'affiche pas les mesures du précédent
  const shown = measurements.filter((m) => m.device_id === selectedId)
  const latest = shown[0]
  const names = Object.fromEntries(devices.map((d) => [d.id, d.name]))

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>🌲 ForestFireGuard</h1>
          <p className="subtitle">Détection précoce des incendies de forêt — IoT &amp; IA</p>
        </div>
        <div className="status">
          {error ? (
            <span className="pill pill-error">{error}</span>
          ) : health ? (
            <>
              <span className="pill">API ✓</span>
              <span className={`pill ${health.mqtt.connected ? '' : 'pill-warn'}`}>
                MQTT {health.mqtt.connected ? '✓' : '✗'}
              </span>
              <span className="pill">BD : {health.storage}</span>
              <span className={`pill ${health.ai_model_loaded ? '' : 'pill-warn'}`}>
                IA {health.ai_model_loaded ? '✓' : '✗'}
              </span>
            </>
          ) : (
            <span className="pill">Connexion…</span>
          )}
        </div>
      </header>

      <section className="panel devices-panel">
        <h2>Capteurs</h2>
        <DeviceList devices={devices} selectedId={selectedId} onSelect={setSelectedId} />
      </section>

      {selected && (
        <h2 className="section-title">
          {selected.name}
          {selected.status === 'hors ligne' && (
            <span className="muted"> — hors ligne, dernières valeurs reçues</span>
          )}
        </h2>
      )}
      <section className={`cards ${selected?.status === 'hors ligne' ? 'cards-offline' : ''}`}>
        <StatCard label="Température" value={latest?.temperature} unit="°C" />
        <StatCard label="Humidité" value={latest?.humidity} unit="%" />
        <StatCard label="Fumée / gaz" value={latest?.smoke} unit="%" />
        <StatCard label="Vent" value={latest?.wind} unit="km/h" />
        <div className="card">
          <span className="card-label">Flamme</span>
          {latest ? (
            <span className={`badge badge-flame ${latest.flame ? 'risk-high' : 'risk-low'}`}>
              {latest.flame ? '🔥 détectée' : 'aucune'}
            </span>
          ) : (
            <span className="card-value">—</span>
          )}
        </div>
        <div className="card">
          <span className="card-label">Niveau de risque</span>
          {latest ? <RiskBadge level={latest.risk.level} label={latest.risk.label} large /> : <span className="card-value">—</span>}
          {latest?.risk.reasons.length > 0 && (
            <span className="card-hint">{latest.risk.reasons.join(' · ')}</span>
          )}
        </div>
      </section>

      <section className="grid">
        <div className="panel panel-wide">
          <h2>Évolution des mesures</h2>
          <MeasurementsChart measurements={shown} />
        </div>
        <div className="panel">
          <h2>Alertes (tous les capteurs)</h2>
          <AlertsList alerts={alerts} names={names} />
        </div>
      </section>

      <section className="panel">
        <h2>Historique</h2>
        <HistoryTable measurements={shown.slice(0, 15)} />
      </section>

      <footer className="footer">
        {latest ? `Dernière mesure : ${new Date(latest.timestamp).toLocaleString('fr-FR')} (${latest.device_id})` : 'En attente de mesures…'}
      </footer>
    </div>
  )
}

import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { fetchAlerts, fetchHistory, fetchMeasurements } from '../api'
import AlertsList from '../components/AlertsList'
import AnomalyPanel from '../components/AnomalyPanel'
import CameraPanel from '../components/CameraPanel'
import CommandPanel from '../components/CommandPanel'
import ForecastPanel from '../components/ForecastPanel'
import HistoryChart from '../components/HistoryChart'
import HistoryTable from '../components/HistoryTable'
import MeasurementsChart from '../components/MeasurementsChart'
import RiskBadge from '../components/RiskBadge'
import StatCard from '../components/StatCard'
import WeatherPanel from '../components/WeatherPanel'
import { isOffline, lastSeenText } from '../format'
import usePolling from '../hooks/usePolling'

const PERIODS = [['live', 'Direct'], ['1h', '1 heure'], ['24h', '24 heures'], ['7d', '7 jours']]

function PeriodChart({ deviceId, period }) {
  const { data, error } = usePolling(() => fetchHistory(deviceId, period), 30000, `${deviceId}|${period}`)
  if (error) return <p className="empty">Historique indisponible ({error})</p>
  if (!data) return <p className="empty">Chargement…</p>
  return <HistoryChart points={data} period={period} />
}

export default function DevicePage({ devices, names }) {
  const { id } = useParams()
  const [period, setPeriod] = useState('live')
  const { data: measurements } = usePolling(() => fetchMeasurements(id), 2000, id)
  const { data: alerts } = usePolling(() => fetchAlerts(id), 2000, id)

  const back = <Link to="/" className="back">← Tous les capteurs</Link>
  if (!devices) return <>{back}<p className="empty">Chargement…</p></>
  const device = devices.find((d) => d.id === id)
  if (!device) return <>{back}<p className="empty">Capteur inconnu : {id}</p></>

  const offline = isOffline(device)
  const latest = device.last_measurement

  return (
    <>
      {back}
      <section className="panel devices-panel">
        <h2 className="device-title">
          {device.name}
          <span className={`badge ${offline ? 'risk-offline' : device.status === 'maintenance' ? 'risk-medium' : 'risk-low'}`}>
            {device.status}
          </span>
        </h2>
        <dl className="facts">
          <div><dt>Identifiant</dt><dd>{device.id}</dd></div>
          <div><dt>Zone</dt><dd>{device.zone ?? '—'}</dd></div>
          <div>
            <dt>Position GPS</dt>
            <dd>{device.lat != null && device.lng != null ? `${device.lat.toFixed(4)}, ${device.lng.toFixed(4)}` : '—'}</dd>
          </div>
          <div><dt>Installé le</dt><dd>{new Date(`${device.installed_at}T00:00`).toLocaleDateString('fr-FR')}</dd></div>
          <div><dt>Dernière mesure</dt><dd>{lastSeenText(device.last_seen)}</dd></div>
        </dl>
        {!device.configured && <p className="muted">Fiche créée automatiquement, à compléter (nom, zone, GPS).</p>}
      </section>

      <section className={`cards ${offline ? 'cards-offline' : ''}`}>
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
          <span className="card-label">{offline ? 'Dernier risque connu' : 'Niveau de risque'}</span>
          {latest ? <RiskBadge level={latest.risk.level} label={latest.risk.label} large /> : <span className="card-value">—</span>}
          {latest?.risk.reasons.length > 0 && (
            <span className="card-hint">{latest.risk.reasons.join(' · ')}</span>
          )}
        </div>
      </section>

      <ForecastPanel device={device} measurements={measurements ?? []} />
      <AnomalyPanel insight={device.insight} />
      <CameraPanel key={`camera-${device.id}`} device={device} />
      <WeatherPanel device={device} />
      <CommandPanel key={device.id} device={device} />

      <section className="grid">
        <div className="panel">
          <div className="panel-head">
            <h2>Évolution des mesures</h2>
            <div className="periods" role="group" aria-label="Période">
              {PERIODS.map(([value, text]) => (
                <button key={value} type="button" aria-pressed={value === period} onClick={() => setPeriod(value)}>
                  {text}
                </button>
              ))}
            </div>
          </div>
          {period === 'live' ? (
            <MeasurementsChart measurements={measurements ?? []} />
          ) : (
            <PeriodChart deviceId={id} period={period} />
          )}
        </div>
        <div className="panel">
          <h2>Alertes de ce capteur</h2>
          <AlertsList alerts={alerts ?? []} names={names} />
        </div>
      </section>

      <section className="panel">
        <h2>Historique</h2>
        <HistoryTable measurements={(measurements ?? []).slice(0, 15)} names={names} />
      </section>
    </>
  )
}

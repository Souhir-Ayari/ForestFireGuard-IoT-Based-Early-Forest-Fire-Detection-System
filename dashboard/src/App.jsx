import { Link, Route, Routes } from 'react-router-dom'
import { fetchAlerts, fetchDevices, fetchHealth } from './api'
import { logout } from './auth'
import AlarmBanner from './components/AlarmBanner'
import useAlarm from './hooks/useAlarm'
import usePolling from './hooks/usePolling'
import AdminPage from './pages/AdminPage'
import DevicePage from './pages/DevicePage'
import HomePage from './pages/HomePage'
import { useUser } from './user'

const NO_ALERTS = []

const loadAll = () => Promise.all([fetchHealth(), fetchDevices(), fetchAlerts(null, 100)])

export default function App() {
  const user = useUser()
  const { data, error } = usePolling(loadAll, 2000)
  const [health, devices, alerts] = data ?? [null, null, NO_ALERTS]
  const alarm = useAlarm(alerts)
  const names = Object.fromEntries((devices ?? []).map((d) => [d.id, d.name]))

  return (
    <div className="app">
      <AlarmBanner alarm={alarm} names={names} />
      <header className="header">
        <div>
          <h1><Link to="/">🌲 ForestFireGuard</Link></h1>
          <p className="subtitle">Détection précoce des incendies de forêt — IoT &amp; IA</p>
        </div>
        <div className="status">
          <button type="button" className={`pill sound ${alarm.soundOn ? '' : 'pill-warn'}`} onClick={alarm.toggleSound}>
            {alarm.soundOn ? '🔊 Son activé' : '🔇 Activer le son'}
          </button>
          {error ? (
            <span className="pill pill-error">Serveur injoignable ({error})</span>
          ) : health ? (
            <>
              <span className="pill">API ✓</span>
              <span className={`pill ${health.mqtt.connected ? '' : 'pill-warn'}`}>
                MQTT {health.mqtt.connected ? '✓' : '✗'}
              </span>
              <span className="pill">BD : {health.storage}</span>
              {(health.notifications.telegram || health.notifications.email) && (
                <span className="pill">
                  📩 {[health.notifications.telegram && 'Telegram', health.notifications.email && 'E-mail'].filter(Boolean).join(' + ')}
                </span>
              )}
              <span className={`pill ${health.ai_model_loaded ? '' : 'pill-warn'}`}>
                IA {health.ai_model_loaded ? '✓' : '✗'}
              </span>
            </>
          ) : (
            <span className="pill">Connexion…</span>
          )}
          {user.role === 'admin' && <Link to="/administration" className="pill">⚙️ Administration</Link>}
          {user.email && (
            <>
              <span className="pill">👤 {user.email} ({user.role})</span>
              <button type="button" className="pill sound" onClick={logout}>Se déconnecter</button>
            </>
          )}
        </div>
      </header>

      <Routes>
        <Route path="/" element={<HomePage devices={devices ?? []} alerts={alerts} names={names} />} />
        <Route path="/capteurs/:id" element={<DevicePage devices={devices} names={names} />} />
        <Route path="/administration" element={<AdminPage devices={devices ?? []} />} />
        <Route path="*" element={<p className="empty">Page inconnue. <Link to="/">Retour à l'accueil</Link></p>} />
      </Routes>
    </div>
  )
}

import { useState } from 'react'
import { sendCommand } from '../api'
import { isOffline, timeText } from '../format'
import { useUser } from '../user'

const LABELS = {
  silence: 'Couper le buzzer',
  test: 'Tester les LEDs',
  interval: "Changer la fréquence d'envoi",
  reboot: 'Redémarrer',
}
const INTERVALS = [1, 2, 5, 10, 20]
const ACK_TIMEOUT_MS = 10000

function resultText(command) {
  const name = LABELS[command.command] + (command.value ? ` (${command.value} s)` : '')
  if (command.status === 'exécutée') return `✅ ${name} : confirmé par l'ESP32 à ${timeText(command.ack_at)}`
  if (command.status === 'refusée') return `❌ ${name} : refusé par l'ESP32`
  if (Date.now() - new Date(command.sent_at) < ACK_TIMEOUT_MS) return `⏳ ${name} : envoyé, en attente de confirmation…`
  return `⚠️ ${name} : l'ESP32 n'a pas répondu`
}

export default function CommandPanel({ device }) {
  const [interval, setIntervalValue] = useState(2)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const isAdmin = useUser().role === 'admin'
  const disabled = busy || !isAdmin || isOffline(device)

  async function run(command, value) {
    if (command === 'reboot' && !window.confirm(
      "Redémarrer ce capteur ? Remets d'abord le gaz au minimum et la flamme à zéro : il se recalibre au démarrage.",
    )) return
    setBusy(true)
    try {
      await sendCommand(device.id, command, value)
      setError(null)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel devices-panel">
      <h2>Commandes à distance</h2>
      <div className="commands">
        <button type="button" className="button" disabled={disabled} onClick={() => run('silence')}>🔕 Couper le buzzer (5 min)</button>
        <button type="button" className="button" disabled={disabled} onClick={() => run('test')}>💡 Tester les LEDs</button>
        <span className="command-group">
          <label>
            Une mesure toutes les{' '}
            <select value={interval} onChange={(e) => setIntervalValue(Number(e.target.value))}>
              {INTERVALS.map((s) => <option key={s} value={s}>{s} s</option>)}
            </select>
          </label>
          <button type="button" className="button" disabled={disabled} onClick={() => run('interval', interval)}>Appliquer</button>
        </span>
        <button type="button" className="button" disabled={disabled} onClick={() => run('reboot')}>🔄 Redémarrer</button>
      </div>
      {!isAdmin && <p className="muted">🔒 Réservé à l'administrateur.</p>}
      {isOffline(device) && <p className="muted">Capteur hors ligne : les commandes sont désactivées.</p>}
      {error ? (
        <p className="error-text">Commande non envoyée : {error}</p>
      ) : (
        device.last_command && <p className="command-result" role="status">{resultText(device.last_command)}</p>
      )}
    </section>
  )
}

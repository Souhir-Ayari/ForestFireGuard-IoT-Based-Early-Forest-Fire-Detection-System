import { useState } from 'react'
import { updateDevice } from '../api'

function DeviceRow({ device }) {
  // null : pas de modification en cours, on affiche les valeurs du serveur
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null)
  const values = draft ?? { name: device.name, zone: device.zone ?? '' }
  const formId = `device-${device.id}`
  const inMaintenance = device.status === 'maintenance'

  async function save(changes, done) {
    setBusy(true)
    try {
      await updateDevice(device.id, changes)
      setMessage({ ok: true, text: done })
      return true
    } catch (e) {
      setMessage({ ok: false, text: `Non enregistré : ${e.message}` })
      return false
    } finally {
      setBusy(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    const changes = { name: values.name.trim(), zone: values.zone.trim() }
    if (await save(changes, '✅ Enregistré')) setDraft(null)
  }

  return (
    <tr>
      <td>{device.id}</td>
      <td>
        <input form={formId} aria-label={`Nom de ${device.id}`} required pattern=".*\S.*" maxLength={80}
          value={values.name} onChange={(e) => setDraft({ ...values, name: e.target.value })} />
      </td>
      <td>
        <input form={formId} aria-label={`Zone de ${device.id}`} maxLength={80}
          value={values.zone} onChange={(e) => setDraft({ ...values, zone: e.target.value })} />
      </td>
      <td>{device.status}</td>
      <td>
        <form id={formId} className="row-actions" onSubmit={submit}>
          <button type="submit" className="button button-main" disabled={busy || !draft}>Enregistrer</button>
          <button type="button" className="button" disabled={busy}
            onClick={() => save({ maintenance: !inMaintenance }, inMaintenance ? '✅ Remis en service' : '✅ En maintenance')}>
            {inMaintenance ? 'Remettre en service' : '🔧 Maintenance'}
          </button>
          {message && <span role="status" className={message.ok ? 'muted' : 'error-text'}>{message.text}</span>}
        </form>
      </td>
    </tr>
  )
}

export default function DeviceAdmin({ devices }) {
  return (
    <section className="panel devices-panel">
      <h2>Capteurs</h2>
      <p className="muted">En maintenance, un capteur ne déclenche plus d'alerte « hors ligne ».</p>
      <div className="table-wrap">
        <table className="admin-table">
          <thead><tr><th>Identifiant</th><th>Nom</th><th>Zone</th><th>État</th><th>Actions</th></tr></thead>
          <tbody>{devices.map((d) => <DeviceRow key={d.id} device={d} />)}</tbody>
        </table>
      </div>
    </section>
  )
}

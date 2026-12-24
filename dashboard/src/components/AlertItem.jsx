import { useState } from 'react'
import { updateAlert } from '../api'
import { timeText } from '../format'
import RiskBadge from './RiskBadge'

const STATUS_CLASSES = { nouvelle: 'status-new', vue: 'status-seen', 'traitée': 'status-done' }

export default function AlertItem({ alert, names }) {
  // Réponse du serveur à notre dernière modification, affichée sans attendre la mise à jour suivante
  const [saved, setSaved] = useState(null)
  const [editing, setEditing] = useState(false)
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const a = saved && saved.updated_at > (alert.updated_at ?? '') ? saved : alert

  async function save(changes) {
    setBusy(true)
    try {
      setSaved(await updateAlert(a.id, changes))
      setEditing(false)
      setError(null)
    } catch (e) {
      setError(`Non enregistré : ${e.message}`)
    } finally {
      setBusy(false)
    }
  }

  function submit(event) {
    event.preventDefault()
    save({ status: 'traitée', comment: comment.trim() })
  }

  return (
    <li className={`alert ${a.status === 'traitée' ? 'alert-done' : ''}`}>
      <div className="alert-head">
        {a.type === 'hors_ligne' ? (
          <span className="badge risk-offline">{a.label}</span>
        ) : (
          <RiskBadge level={a.level} label={a.label} />
        )}
        <span className={`status-tag ${STATUS_CLASSES[a.status]}`}>{a.status}</span>
        <span className="muted">{timeText(a.timestamp)} · {names[a.device_id] ?? a.device_id}</span>
      </div>
      <p>{a.message}</p>
      {a.updated_by && <p className="muted">{a.status} par {a.updated_by}</p>}
      {a.comment && <p className="alert-comment">💬 {a.comment}</p>}

      {editing ? (
        <form className="alert-form" onSubmit={submit}>
          <textarea
            autoFocus
            rows={2}
            maxLength={500}
            aria-label="Commentaire"
            placeholder="Commentaire (facultatif) : fausse alerte, pompiers prévenus…"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <button type="submit" className="button button-main" disabled={busy}>Marquer traitée</button>
          <button type="button" className="button" onClick={() => setEditing(false)}>Annuler</button>
        </form>
      ) : (
        a.status !== 'traitée' && (
          <div className="alert-actions">
            {a.status === 'nouvelle' && (
              <button type="button" className="button" disabled={busy} onClick={() => save({ status: 'vue' })}>
                Marquer vue
              </button>
            )}
            <button type="button" className="button" disabled={busy} onClick={() => setEditing(true)}>Traiter</button>
          </div>
        )
      )}
      {error && <p className="error-text">{error}</p>}
    </li>
  )
}

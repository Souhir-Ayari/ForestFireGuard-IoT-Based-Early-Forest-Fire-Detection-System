import { useEffect, useState } from 'react'
import { analysePhoto } from '../api'

const RESULTS = {
  normal: ['✅ Ni feu ni fumée détectés', 'risk-low'],
  'fumée': ['💨 Fumée détectée', 'risk-medium'],
  feu: ['🔥 Feu détecté', 'risk-high'],
}
const ORDER = ['feu', 'fumée', 'normal']

export default function CameraPanel({ device }) {
  const [photo, setPhoto] = useState(null) // adresse locale de l'image affichée
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo) }, [photo])

  async function choose(event) {
    const file = event.target.files[0]
    event.target.value = '' // permet de choisir deux fois la même photo
    if (!file) return
    setPhoto(URL.createObjectURL(file))
    setResult(null)
    setError(null)
    setBusy(true)
    try {
      setResult(await analysePhoto(device.id, file))
    } catch (e) {
      setError(`Analyse impossible : ${e.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel devices-panel">
      <h2>📷 Caméra intelligente</h2>
      <p className="muted">Choisis une photo de cette zone : l'IA cherche du feu ou de la fumée. La photo n'est pas enregistrée.</p>
      <label className={`button button-main file-button ${busy ? 'file-busy' : ''}`}>
        {busy ? 'Analyse…' : 'Choisir une photo'}
        <input type="file" accept="image/*" disabled={busy} onChange={choose} />
      </label>
      {error && <p className="error-text" role="alert">{error}</p>}
      {photo && (
        <div className="camera">
          <img src={photo} alt="Analysée par l'IA" />
          {result && (
            <div role="status">
              <p className={`ai-message ${RESULTS[result.label][1]}`}>{RESULTS[result.label][0]}</p>
              {ORDER.map((name) => {
                const percent = Math.round(result.probabilities[name] * 100)
                return (
                  <div key={name} className="probability">
                    <span>{name}</span>
                    <span className="bar"><i className={`bar-${RESULTS[name][1]}`} style={{ width: `${percent}%` }} /></span>
                    <span>{percent} %</span>
                  </div>
                )
              })}
              {result.alert_id && <p className="muted">Une alerte a été créée.</p>}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

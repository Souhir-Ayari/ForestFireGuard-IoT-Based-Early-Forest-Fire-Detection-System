import { useEffect, useState } from 'react'
import { fetchSpread } from '../api'
import { SPREAD_COLORS } from './SpreadLayer'

const DIRECTIONS = [
  [0, 'du nord'], [45, 'du nord-est'], [90, "de l'est"], [135, 'du sud-est'],
  [180, 'du sud'], [225, 'du sud-ouest'], [270, "de l'ouest"], [315, 'du nord-ouest'],
]
const directionText = (degrees) => DIRECTIONS[Math.round(degrees / 45) % 8][1]
const FRAME_MS = 200
const STEP_MIN = 1.5

// `simulation` : { spread, minute } affichée sur la carte, ou null
export default function SpreadControls({ devices, simulation, onChange }) {
  const usable = devices.filter((d) => d.lat != null && d.lng != null && d.last_measurement)
  const [chosenId, setChosenId] = useState(null)
  const [windFrom, setWindFrom] = useState('')
  const [playing, setPlaying] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const deviceId = chosenId ?? usable[0]?.id
  const spread = simulation?.spread
  const minute = simulation?.minute ?? 0

  useEffect(() => {
    if (!playing || !spread) return undefined
    if (minute >= spread.minutes) {
      setPlaying(false)
      return undefined
    }
    const timer = setTimeout(() => onChange({ spread, minute: Math.min(spread.minutes, minute + STEP_MIN) }), FRAME_MS)
    return () => clearTimeout(timer)
  }, [playing, spread, minute, onChange])

  if (usable.length === 0) return null

  async function run() {
    setBusy(true)
    setError(null)
    try {
      onChange({ spread: await fetchSpread(deviceId, windFrom), minute: 0 })
      setPlaying(true)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function clear() {
    setPlaying(false)
    onChange(null)
  }

  const burnt = spread ? spread.cells.filter((c) => c[2] <= minute).length * spread.cell_ha : 0

  return (
    <div className="spread">
      <h3>🔥 Simuler la propagation d'un feu</h3>
      <div className="commands">
        <label>
          Départ :{' '}
          <select value={deviceId} onChange={(e) => setChosenId(e.target.value)}>
            {usable.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
        <label>
          Vent venant :{' '}
          <select value={windFrom} onChange={(e) => setWindFrom(e.target.value)}>
            <option value="">selon la météo</option>
            {DIRECTIONS.map(([degrees, text]) => <option key={degrees} value={degrees}>{text}</option>)}
          </select>
        </label>
        <button type="button" className="button button-main" disabled={busy} onClick={run}>
          {busy ? 'Calcul…' : 'Simuler 1 heure'}
        </button>
        {spread && <button type="button" className="button" onClick={clear}>Effacer</button>}
      </div>
      {error && <p className="error-text" role="alert">{error}</p>}
      {spread && (
        <>
          <div className="commands spread-time">
            <button type="button" className="button" onClick={() => {
              if (!playing && minute >= spread.minutes) onChange({ spread, minute: 0 })
              setPlaying(!playing)
            }}>
              {playing ? '⏸ Pause' : '▶ Lecture'}
            </button>
            <input type="range" aria-label="Minute de la simulation" min={0} max={spread.minutes} step={STEP_MIN} value={minute}
              onChange={(e) => { setPlaying(false); onChange({ spread, minute: Number(e.target.value) }) }} />
            <strong>{Math.round(minute)} min · {burnt < 10 ? burnt.toFixed(1) : Math.round(burnt)} ha</strong>
          </div>
          <p className="muted map-legend">
            {SPREAD_COLORS.map(([limit, color]) => <span key={limit}><i style={{ background: color }} /> avant {limit} min</span>)}
          </p>
          <p>
            Vent de {spread.wind} km/h venant {directionText(spread.wind_from)}, humidité {spread.humidity} %.{' '}
            {spread.reached.length === 0
              ? 'Aucun autre capteur atteint en une heure.'
              : `Atteint : ${spread.reached.map((r) => `${r.name} en ${r.minutes} min`).join(', ')}.`}
          </p>
          <p className="muted">Estimation simplifiée : le relief, la végétation et les pompiers ne sont pas pris en compte.</p>
        </>
      )}
    </div>
  )
}

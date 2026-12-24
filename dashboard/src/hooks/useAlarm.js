import { useCallback, useEffect, useRef, useState } from 'react'
import { updateAlert } from '../api'

const STORAGE_KEY = 'ffg-alarm-seen-at'
// À l'ouverture de la page, une alerte plus ancienne ne déclenche pas l'alarme
const MAX_AGE_MS = 10 * 60 * 1000
const TITLE = 'ForestFireGuard — Tableau de bord'

function beep(ctx) {
  // Deux notes, comme une sirène
  for (const [offset, frequency] of [[0, 880], [0.25, 660]]) {
    const start = ctx.currentTime + offset
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.frequency.value = frequency
    gain.gain.setValueAtTime(0.2, start)
    gain.gain.exponentialRampToValueAtTime(0.001, start + 0.22)
    osc.connect(gain).connect(ctx.destination)
    osc.start(start)
    osc.stop(start + 0.23)
  }
}

// Alarme : active tant qu'il existe une alerte élevée récente encore « nouvelle »
export default function useAlarm(alerts) {
  const [seenAt, setSeenAt] = useState(() =>
    Math.max(Number(localStorage.getItem(STORAGE_KEY)) || 0, Date.now() - MAX_AGE_MS),
  )
  const [soundOn, setSoundOn] = useState(false)
  const audio = useRef(null)

  const unseen = alerts.filter(
    (a) => a.level === 2 && a.status === 'nouvelle' && Date.parse(a.timestamp) > seenAt,
  )
  const ringing = unseen.length > 0

  const acknowledge = useCallback(() => {
    if (unseen.length === 0) return
    const latest = Math.max(...unseen.map((a) => Date.parse(a.timestamp)))
    localStorage.setItem(STORAGE_KEY, String(latest))
    setSeenAt(latest)
    // L'alarme s'arrête tout de suite ici ; le statut « vue » l'arrête aussi sur les autres écrans
    for (const a of unseen) {
      updateAlert(a.id, { status: 'vue' }).catch((e) => console.error('Alerte non mise à jour', e))
    }
  }, [unseen])

  // Le navigateur n'autorise le son qu'après un clic : c'est ce clic qui crée l'AudioContext
  const toggleSound = useCallback(() => {
    if (soundOn) {
      setSoundOn(false)
      return
    }
    audio.current ??= new AudioContext()
    audio.current.resume()
    beep(audio.current)
    setSoundOn(true)
  }, [soundOn])

  useEffect(() => {
    if (!ringing || !soundOn) return undefined
    const id = setInterval(() => beep(audio.current), 1000)
    return () => clearInterval(id)
  }, [ringing, soundOn])

  useEffect(() => {
    if (!ringing) return undefined
    let on = false
    const blink = () => {
      on = !on
      document.title = on ? '🔥 ALERTE' : TITLE
    }
    blink()
    const id = setInterval(blink, 1000)
    return () => {
      clearInterval(id)
      document.title = TITLE
    }
  }, [ringing])

  return { unseen, ringing, acknowledge, soundOn, toggleSound }
}

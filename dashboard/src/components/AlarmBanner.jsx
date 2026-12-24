import { Link } from 'react-router-dom'
import { deviceUrl } from '../format'

export default function AlarmBanner({ alarm, names }) {
  if (!alarm.ringing) return null
  // Une ligne par capteur : son alerte la plus récente (la liste est déjà triée)
  const byDevice = [...new Map([...alarm.unseen].reverse().map((a) => [a.device_id, a])).values()]

  return (
    <>
      <div className="alarm-frame" aria-hidden="true" />
      <div className="alarm" role="alert">
        <div>
          <strong className="alarm-title">🔥 ALERTE INCENDIE</strong>
          {byDevice.map((a) => (
            <p key={a.device_id}>
              <Link to={deviceUrl(a.device_id)}>{names[a.device_id] ?? a.device_id}</Link> — {a.message}
            </p>
          ))}
        </div>
        <button type="button" className="alarm-button" onClick={alarm.acknowledge}>
          J'ai vu
        </button>
      </div>
    </>
  )
}

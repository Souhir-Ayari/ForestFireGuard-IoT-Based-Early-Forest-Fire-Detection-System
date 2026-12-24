import AlertItem from './AlertItem'

export default function AlertsList({ alerts, names, tall = false, empty = 'Aucune alerte ✅' }) {
  if (alerts.length === 0) return <p className="empty">{empty}</p>

  return (
    <ul className={`alerts ${tall ? 'alerts-tall' : ''}`}>
      {alerts.map((a) => <AlertItem key={a.id} alert={a} names={names} />)}
    </ul>
  )
}

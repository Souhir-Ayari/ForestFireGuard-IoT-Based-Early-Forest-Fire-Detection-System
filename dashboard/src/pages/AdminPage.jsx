import { Link } from 'react-router-dom'
import AccountAdmin from '../components/AccountAdmin'
import DeviceAdmin from '../components/DeviceAdmin'
import { useUser } from '../user'

export default function AdminPage({ devices }) {
  const back = <Link to="/" className="back">← Tableau de bord</Link>
  if (useUser().role !== 'admin') {
    return <>{back}<p className="empty">🔒 Page réservée à l'administrateur.</p></>
  }
  return (
    <>
      {back}
      <DeviceAdmin devices={devices} />
      <AccountAdmin />
    </>
  )
}

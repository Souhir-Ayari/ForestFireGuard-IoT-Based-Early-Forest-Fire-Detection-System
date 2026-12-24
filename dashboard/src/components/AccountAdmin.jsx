import { useState } from 'react'
import { fetchAccounts, updateRole } from '../api'
import usePolling from '../hooks/usePolling'
import { useUser } from '../user'

export default function AccountAdmin() {
  const user = useUser()
  const [version, setVersion] = useState(0) // augmente après un changement, pour relire la liste
  const { data: accounts, error } = usePolling(fetchAccounts, 30000, `${version}`)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null)

  async function change(account, role) {
    const question = role ? `Donner le rôle « ${role} » à ${account.email} ?` : `Retirer tout accès à ${account.email} ?`
    if (!window.confirm(question)) return
    setBusy(true)
    try {
      await updateRole(account.uid, role)
      setMessage({ ok: true, text: `✅ ${account.email} : ${role ?? 'aucun accès'}` })
      setVersion((v) => v + 1)
    } catch (e) {
      setMessage({ ok: false, text: `Non enregistré : ${e.message}` })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel devices-panel">
      <h2>Comptes</h2>
      <p className="muted">Pour créer un compte ou changer un mot de passe : 7_creer_compte.bat, sur le PC du serveur.</p>
      {!accounts ? (
        <p className="empty">{error ?? 'Chargement…'}</p>
      ) : (
        <div className="table-wrap">
          <table className="admin-table">
            <thead><tr><th>E-mail</th><th>Rôle</th></tr></thead>
            <tbody>
              {accounts.map((a) => (
                <tr key={a.uid}>
                  <td>{a.email ?? a.uid}</td>
                  <td>
                    {a.uid === user.uid ? (
                      `${a.role} (toi)`
                    ) : (
                      <select aria-label={`Rôle de ${a.email}`} disabled={busy} value={a.role ?? ''}
                        onChange={(e) => change(a, e.target.value || null)}>
                        <option value="admin">admin</option>
                        <option value="garde">garde</option>
                        <option value="">aucun accès</option>
                      </select>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {message && <p role="status" className={message.ok ? 'muted' : 'error-text'}>{message.text}</p>}
    </section>
  )
}

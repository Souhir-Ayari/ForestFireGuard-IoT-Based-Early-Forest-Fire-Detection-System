import { useEffect, useState } from 'react'
import { fetchAuthConfig, fetchMe } from '../api'
import { logout, startAuth } from '../auth'
import LoginPage from '../pages/LoginPage'
import { UserContext } from '../user'

const RETRY_MS = 3000

// Affiche `children` seulement pour un utilisateur autorisé. Le serveur vérifie aussi chaque appel.
export default function AuthGate({ children }) {
  const [config, setConfig] = useState(null)
  const [account, setAccount] = useState(undefined) // undefined : pas encore connu, null : déconnecté
  const [user, setUser] = useState(null)
  const [error, setError] = useState(null)
  const [attempt, setAttempt] = useState(0)

  const enabled = config?.enabled
  const apiKey = config?.api_key
  const ready = config && (!enabled || account)

  // 1. La connexion est-elle demandée par le serveur ?
  useEffect(() => {
    if (config) return undefined
    let active = true
    let timer
    fetchAuthConfig().then(
      (c) => { if (active) { setConfig(c); setError(null) } },
      () => {
        if (!active) return
        setError('Serveur injoignable. Lance 1_lancer_serveur.bat, la page se mettra à jour toute seule.')
        timer = setTimeout(() => setAttempt((n) => n + 1), RETRY_MS)
      },
    )
    return () => { active = false; clearTimeout(timer) }
  }, [config, attempt])

  // 2. Suivre la connexion et la déconnexion
  useEffect(() => {
    if (!enabled) return undefined
    return startAuth(apiKey, (a) => {
      setUser(null)
      setError(null)
      setAccount(a)
    })
  }, [enabled, apiKey])

  // 3. Demander au serveur le rôle de cet utilisateur
  useEffect(() => {
    if (!ready) return undefined
    let active = true
    fetchMe().then(
      (u) => { if (active) setUser(u) },
      (e) => { if (active) setError(e.message) },
    )
    return () => { active = false }
  }, [ready, account])

  if (user) return <UserContext.Provider value={user}>{children}</UserContext.Provider>
  if (enabled && account === null) return <LoginPage />
  return (
    <main className="login">
      <div className="panel">
        <h1>🌲 ForestFireGuard</h1>
        <p className={error ? 'error-text' : 'muted'}>{error ?? 'Chargement…'}</p>
        {error && account && (
          <button type="button" className="button" onClick={logout}>Se déconnecter</button>
        )}
      </div>
    </main>
  )
}

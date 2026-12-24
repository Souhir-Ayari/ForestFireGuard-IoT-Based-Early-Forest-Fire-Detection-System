import { useEffect, useState } from 'react'

// Appelle `load` tout de suite puis toutes les `intervalMs`. `key` : ce dont dépend la requête
// (capteur, période...) ; quand elle change, on recharge et les anciennes données sont ignorées.
export default function usePolling(load, intervalMs, key = '') {
  const [state, setState] = useState({ key, data: null, error: null })

  useEffect(() => {
    let active = true
    async function refresh() {
      try {
        const data = await load()
        if (active) setState({ key, data, error: null })
      } catch (e) {
        if (active) {
          setState((s) => ({ key, data: s.key === key ? s.data : null, error: e.message }))
        }
      }
    }
    refresh()
    const id = setInterval(refresh, intervalMs)
    return () => {
      active = false
      clearInterval(id)
    }
    // `load` change à chaque rendu : c'est `key` qui dit quand recharger
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, intervalMs])

  return state.key === key ? state : { key, data: null, error: null }
}

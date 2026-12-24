import { useCallback, useState } from 'react'
import { fetchMeasurements } from '../api'
import AlertsList from '../components/AlertsList'
import DeviceList from '../components/DeviceList'
import DeviceSidebar from '../components/DeviceSidebar'
import ForestMap from '../components/ForestMap'
import HistoryTable from '../components/HistoryTable'
import SpreadControls from '../components/SpreadControls'
import usePolling from '../hooks/usePolling'

export default function HomePage({ devices, alerts, names }) {
  const { data: measurements } = usePolling(() => fetchMeasurements(null, 15), 2000)
  const [selectedId, setSelectedId] = useState(null)
  const closeSidebar = useCallback(() => setSelectedId(null), [])
  const [simulation, setSimulation] = useState(null)
  const [showAll, setShowAll] = useState(false)
  const pending = alerts.filter((a) => a.status !== 'traitée')
  const selected = devices.find((d) => d.id === selectedId)

  return (
    <>
      <section className="panel devices-panel">
        <h2>Capteurs</h2>
        <DeviceList devices={devices} />
      </section>

      <section className="panel devices-panel">
        <div className="panel-head">
          <h2>Carte de la forêt</h2>
          <span className="muted">Clique sur un capteur pour voir ses mesures</span>
        </div>
        <div className={`map-layout ${selected ? 'map-layout-open' : ''}`}>
          <div>
            <ForestMap devices={devices} selectedId={selectedId} onSelect={setSelectedId} simulation={simulation} />
            <SpreadControls devices={devices} simulation={simulation} onChange={setSimulation} />
          </div>
          {selected && <DeviceSidebar device={selected} names={names} onClose={closeSidebar} />}
        </div>
      </section>

      <section className="grid">
        <div className="panel">
          <h2>Dernières mesures (tous les capteurs)</h2>
          <HistoryTable measurements={measurements ?? []} names={names} />
        </div>
        <div className="panel">
          <div className="panel-head">
            <h2>Alertes</h2>
            <div className="periods" role="group" aria-label="Filtre des alertes">
              <button type="button" aria-pressed={!showAll} onClick={() => setShowAll(false)}>
                À traiter ({pending.length})
              </button>
              <button type="button" aria-pressed={showAll} onClick={() => setShowAll(true)}>Toutes</button>
            </div>
          </div>
          <AlertsList
            alerts={showAll ? alerts : pending}
            names={names}
            tall
            empty={showAll ? undefined : 'Aucune alerte à traiter ✅'}
          />
        </div>
      </section>
    </>
  )
}

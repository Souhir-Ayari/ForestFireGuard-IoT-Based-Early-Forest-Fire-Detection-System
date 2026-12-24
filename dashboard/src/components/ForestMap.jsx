import { Fragment, useEffect } from 'react'
import { Circle, CircleMarker, LayersControl, MapContainer, TileLayer, Tooltip, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { isOffline } from '../format'
import SpreadLayer from './SpreadLayer'

const RISK_COLORS = ['#2b8a3e', '#f59f00', '#e03131']
const OFFLINE_COLOR = '#868e96'
const DANGER_RADIUS_M = 500

// Cadre la carte sur les capteurs, seulement quand leurs positions changent
function FitToDevices({ positions }) {
  const map = useMap()
  const key = JSON.stringify(positions)
  useEffect(() => {
    map.fitBounds(JSON.parse(key), { padding: [60, 60], maxZoom: 14 })
  }, [map, key])
  return null
}

// La barre latérale réduit la carte : on prévient Leaflet, puis on garde le capteur visible
function KeepVisible({ position }) {
  const map = useMap()
  const key = JSON.stringify(position)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      // Largeur transitoire pendant une remise en page : recadrer maintenant décalerait la carte
      if (entry.contentRect.width < 150) return
      map.invalidateSize({ animate: false })
      const target = JSON.parse(key)
      if (target) map.panInside(target, { padding: [60, 60] })
    })
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, key])
  return null
}

export default function ForestMap({ devices, selectedId, onSelect, simulation }) {
  const selected = devices.find((d) => d.id === selectedId)
  const located = devices.filter((d) => d.lat != null && d.lng != null)
  const missing = devices.filter((d) => d.lat == null || d.lng == null)

  if (located.length === 0) {
    return (
      <p className="empty">
        Aucun capteur n'a encore envoyé sa position GPS : lance Wokwi ou <code>5_lancer_reseau_capteurs.bat</code>.
      </p>
    )
  }

  return (
    <>
      <MapContainer className="map" center={[located[0].lat, located[0].lng]} zoom={13}>
        <LayersControl position="topright">
          <LayersControl.BaseLayer checked name="Plan">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
              maxZoom={19}
            />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer name="Satellite">
            <TileLayer
              attribution="Tiles &copy; Esri — Esri, Maxar, Earthstar Geographics"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              maxZoom={17}
            />
          </LayersControl.BaseLayer>
        </LayersControl>
        <KeepVisible position={selected?.lat != null && selected.lng != null ? [selected.lat, selected.lng] : null} />
        <FitToDevices positions={located.map((d) => [d.lat, d.lng])} />
        {simulation && <SpreadLayer spread={simulation.spread} minute={simulation.minute} />}
        {located.map((d) => {
          const m = d.last_measurement
          const live = m && !isOffline(d)
          const color = live ? RISK_COLORS[m.risk.level] : OFFLINE_COLOR
          const position = [d.lat, d.lng]
          return (
            <Fragment key={d.id}>
              {live && m.risk.level === 2 && (
                <Circle
                  center={position}
                  radius={DANGER_RADIUS_M}
                  interactive={false}
                  pathOptions={{ color, fillColor: color, fillOpacity: 0.3, weight: 2, className: 'danger-zone' }}
                />
              )}
              <CircleMarker
                center={position}
                radius={d.id === selectedId ? 15 : 11}
                pathOptions={{ color: d.id === selectedId ? '#1c7ed6' : '#ffffff', weight: 3, fillColor: color, fillOpacity: 1 }}
                eventHandlers={{ click: () => onSelect(d.id) }}
              >
                <Tooltip permanent direction="top" offset={[0, -12]}>
                  {d.name}{live && ` · ${m.temperature} °C`}
                </Tooltip>
              </CircleMarker>
            </Fragment>
          )
        })}
      </MapContainer>
      <p className="muted map-legend">
        <span><i style={{ background: RISK_COLORS[0] }} /> faible</span>
        <span><i style={{ background: RISK_COLORS[1] }} /> modéré</span>
        <span><i style={{ background: RISK_COLORS[2] }} /> élevé</span>
        <span><i style={{ background: OFFLINE_COLOR }} /> hors ligne</span>
        {missing.length > 0 && <span>Sans position GPS : {missing.map((d) => d.name).join(', ')}</span>}
      </p>
    </>
  )
}

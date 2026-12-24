import { useEffect, useRef } from 'react'
import L from 'leaflet'
import { useMap } from 'react-leaflet'

const PANE = 'spread'
// Du plus ancien (déjà brûlé) au plus récent
export const SPREAD_COLORS = [[15, '#a61e1e'], [30, '#e03131'], [45, '#f76707'], [60, '#fab005']]
const colorAt = (minute) => SPREAD_COLORS.find(([limit]) => minute <= limit)[1]

// Cases brûlées à la minute choisie. Leaflet est utilisé directement : il y a des milliers de cases.
export default function SpreadLayer({ spread, minute }) {
  const map = useMap()
  const cells = useRef([])

  useEffect(() => {
    if (!map.getPane(PANE)) map.createPane(PANE).style.zIndex = 350 // sous les capteurs
    const renderer = L.canvas({ pane: PANE })
    const group = L.layerGroup().addTo(map)
    const { lat, lng, cell_lat: h, cell_lng: w } = spread
    cells.current = spread.cells.map(([x, y, at]) => {
      const bounds = [[lat + (y - 0.5) * h, lng + (x - 0.5) * w], [lat + (y + 0.5) * h, lng + (x + 0.5) * w]]
      const cell = L.rectangle(bounds, {
        renderer, pane: PANE, interactive: false, stroke: false, fillColor: colorAt(at), fillOpacity: 0,
      }).addTo(group)
      return { cell, at }
    })
    map.fitBounds(L.latLngBounds(cells.current.flatMap(({ cell }) => [cell.getBounds()])), { padding: [40, 40], maxZoom: 15 })
    return () => {
      group.remove()
      renderer.remove()
      cells.current = []
    }
  }, [map, spread])

  useEffect(() => {
    for (const { cell, at } of cells.current) {
      const fillOpacity = at <= minute ? 0.6 : 0
      if (cell.options.fillOpacity !== fillOpacity) cell.setStyle({ fillOpacity })
    }
  }, [spread, minute])

  return null
}

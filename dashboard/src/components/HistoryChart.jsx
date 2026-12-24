import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const LINES = [
  ['temperature', 'Température (°C)', '#e8590c'],
  ['humidity', 'Humidité (%)', '#1c7ed6'],
  ['smoke', 'Fumée max (%)', '#868e96'],
  ['wind', 'Vent (km/h)', '#2f9e44', '5 3'],
]

// Courbe résumée (1 h / 24 h / 7 jours). Un trou dans la courbe = aucune mesure à ce moment-là.
export default function HistoryChart({ points, period }) {
  const count = points.filter((p) => p.temperature != null).length
  if (count === 0) return <p className="empty">Aucune mesure résumée sur cette période.</p>

  const label = (iso) =>
    new Date(iso).toLocaleString('fr-FR', {
      ...(period !== '1h' && { day: '2-digit', month: '2-digit' }),
      hour: '2-digit',
      minute: '2-digit',
    })
  // Avec peu de points, une ligne serait invisible : on affiche aussi les points
  const dot = count < 40 ? { r: 2 } : false

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--grid)" />
        <XAxis dataKey="timestamp" tickFormatter={label} tick={{ fontSize: 12 }} minTickGap={32} />
        <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
        <Tooltip labelFormatter={label} />
        <Legend />
        {LINES.map(([key, name, color, dash]) => (
          <Line key={key} type="monotone" dataKey={key} name={name} stroke={color} strokeDasharray={dash}
            strokeWidth={2} dot={dot} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

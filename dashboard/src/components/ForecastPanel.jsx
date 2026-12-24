import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const SERIES = [
  ['temperature', 'Température (°C)', '#e8590c'],
  ['humidity', 'Humidité (%)', '#1c7ed6'],
  ['smoke', 'Fumée (%)', '#868e96'],
]
const PAST_MIN = 2

const minuteText = (m) => (m === 0 ? 'maintenant' : `${m > 0 ? '+' : ''}${Number(m.toFixed(1))} min`)

// Mesures passées (traits pleins) puis valeurs prévues (pointillés), reliées à « maintenant »
function chartData(measurements, forecast) {
  const now = new Date(measurements[0].timestamp)
  const past = measurements
    .map((m) => ({ ...m, minute: (new Date(m.timestamp) - now) / 60000 }))
    .filter((m) => m.minute >= -PAST_MIN)
    .reverse()
  const future = [{ ...measurements[0], minutes: 0 }, ...forecast].map((p) => ({
    minute: p.minutes,
    ...Object.fromEntries(SERIES.map(([key]) => [`${key}_next`, p[key]])),
  }))
  return [...past.slice(0, -1), { ...past.at(-1), ...future[0] }, ...future.slice(1)]
}

export default function ForecastPanel({ device, measurements }) {
  const insight = device.insight
  const forecast = insight?.forecast ?? []
  const warning = insight?.warning

  return (
    <section className="panel devices-panel">
      <h2>🔮 Prédiction de l'IA</h2>
      {!insight ? (
        <p className="empty">En attente de mesures de ce capteur.</p>
      ) : forecast.length === 0 || measurements.length === 0 ? (
        <p className="empty">L'IA a besoin de 2 minutes de mesures sans interruption…</p>
      ) : (
        <>
          <p role="status" className={`ai-message ${warning ? `risk-${warning.level === 2 ? 'high' : 'medium'}` : 'risk-low'}`}>
            {warning
              ? `⚠️ Risque ${warning.label} prévu dans ${warning.minutes} min`
              : '✅ Pas d’aggravation prévue dans les 5 prochaines minutes'}
          </p>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={chartData(measurements, forecast)} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid)" />
              <XAxis
                dataKey="minute" type="number" domain={[-PAST_MIN, 5]} ticks={[-2, -1, 0, 1, 2, 3, 4, 5]}
                tickFormatter={minuteText} tick={{ fontSize: 12 }}
              />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
              <Tooltip labelFormatter={minuteText} />
              <Legend />
              <ReferenceLine x={0} stroke="var(--muted)" />
              {SERIES.map(([key, name, color]) => (
                <Line key={key} dataKey={key} name={name} stroke={color} dot={false} strokeWidth={2} isAnimationActive={false} />
              ))}
              {SERIES.map(([key, name, color]) => (
                <Line key={`${key}_next`} dataKey={`${key}_next`} name={`${name}, prévue`} legendType="none" stroke={color}
                  strokeDasharray="5 4" dot={{ r: 2 }} strokeWidth={2} isAnimationActive={false} />
              ))}
            </LineChart>
          </ResponsiveContainer>
          <p className="muted">Trait plein : mesuré. Pointillés : prévu par l'IA. C'est une estimation, pas une certitude.</p>
        </>
      )}
    </section>
  )
}

export default function AnomalyPanel({ insight }) {
  return (
    <section className="panel devices-panel">
      <h2>🕵️ Comportement du capteur</h2>
      {!insight ? (
        <p className="empty">En attente de mesures de ce capteur.</p>
      ) : insight.anomaly ? (
        <>
          <p role="status" className="ai-message risk-medium">⚠️ Comportement inhabituel : {insight.anomaly}</p>
          <p className="muted">Capteur en panne, ou début de quelque chose : à vérifier sur place.</p>
        </>
      ) : insight.learning_percent < 100 ? (
        <p role="status" className="muted">L'IA apprend le comportement normal de ce capteur : {insight.learning_percent} %</p>
      ) : (
        <p role="status" className="ai-message risk-low">✅ Comportement habituel</p>
      )}
    </section>
  )
}

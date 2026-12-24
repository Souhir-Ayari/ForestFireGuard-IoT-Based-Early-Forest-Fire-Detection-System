"""Détection d'anomalies : l'IA apprend le comportement normal de CHAQUE capteur.

Elle utilise l'algorithme LOF (Local Outlier Factor) : une mesure est inhabituelle si elle est loin
de toutes celles déjà vues. Il n'y a rien à étiqueter : seules les mesures à risque faible servent
d'exemples. Isolation Forest, plus connu, a été essayé : il ne voyait même pas un capteur à -40 °C.
"""
from collections import deque

import numpy as np
from sklearn.neighbors import LocalOutlierFactor

CHANNELS = {
    "temperature": ("température", "°C"), "humidity": ("humidité", "%"),
    "smoke": ("fumée", "%"), "wind": ("vent", "km/h"),
}
MIN_EXAMPLES = 60  # 2 minutes, avec une mesure toutes les 2 s
MAX_EXAMPLES = 1000
RETRAIN_EVERY = 30
MARGIN = 1.3  # plus grand = moins sensible
CONFIRM = 3  # mesures inhabituelles de suite avant de le signaler
# Précision des capteurs : ajoutée aux exemples pour qu'un écart de 1 °C ne soit pas « inhabituel »
SENSOR_NOISE = np.array([0.7, 2, 2, 3])


class AnomalyDetector:
    def __init__(self) -> None:
        self._examples: deque = deque(maxlen=MAX_EXAMPLES)
        self._new = 0
        self._streak = 0
        self._model: LocalOutlierFactor | None = None

    @property
    def learning_percent(self) -> int:
        return 100 if self._model else int(100 * len(self._examples) / MIN_EXAMPLES)

    def _train(self) -> None:
        examples = np.array(self._examples)
        examples = examples + np.random.default_rng(0).normal(0, SENSOR_NOISE, examples.shape)
        self._mean, self._std = examples.mean(axis=0), examples.std(axis=0)
        scaled = (examples - self._mean) / self._std
        self._model = LocalOutlierFactor(n_neighbors=20, novelty=True).fit(scaled)
        self._limit = MARGIN * self._model.score_samples(scaled).min()
        self._new = 0

    def update(self, measurement: dict) -> str | None:
        """Analyse une mesure, puis apprend si elle est normale. Renvoie l'explication, ou None."""
        values = np.array([measurement[name] for name in CHANNELS], float)
        if self._model:
            scaled = (values - self._mean) / self._std
            if self._model.score_samples(scaled[None])[0] < self._limit:
                self._streak += 1
                return self._explain(values, scaled) if self._streak >= CONFIRM else None
        self._streak = 0
        if measurement["risk"]["level"] == 0:
            self._examples.append(values)
            self._new += 1
            if len(self._examples) >= MIN_EXAMPLES and (not self._model or self._new >= RETRAIN_EVERY):
                self._train()
        return None

    def _explain(self, values: np.ndarray, scaled: np.ndarray) -> str:
        i = int(np.abs(scaled).argmax())  # la grandeur la plus éloignée de l'habitude
        label, unit = list(CHANNELS.values())[i]
        return f"{label} de {values[i]:.0f} {unit}, d'habitude environ {self._mean[i]:.0f} {unit}"

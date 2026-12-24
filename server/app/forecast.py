"""Prédiction : température, humidité et fumée des 5 prochaines minutes, et risque prévu.

Le modèle (créé par ml/train_forecast.py) regarde les 2 dernières minutes d'un capteur et estime
de combien chaque valeur va changer. Les règles de risque sont ensuite appliquées aux valeurs prévues.
"""
import logging

import numpy as np

from . import config
from .risk import LABELS, evaluate_rules

log = logging.getLogger(__name__)

CHANNELS = ("temperature", "humidity", "smoke")
LIMITS = {"temperature": (-40, 80), "humidity": (0, 100), "smoke": (0, 100)}
WINDOW_S = 120
STEP_S = 10  # les mesures sont ramenées à un point toutes les 10 s
HORIZONS_MIN = (1, 2, 3, 4, 5)


def window_features(ages: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Entrées du modèle. `ages` : secondes avant maintenant ; `values` : une colonne par grandeur.

    Chaque point est la moyenne des mesures proches (moins de bruit), puis on garde les niveaux
    actuels et leur évolution depuis chaque point passé.
    """
    centers = np.arange(0, WINDOW_S + 1, STEP_S)
    weights = np.exp(-0.5 * ((ages[None, :] - centers[:, None]) / STEP_S) ** 2) + 1e-12
    points = weights @ values / weights.sum(axis=1, keepdims=True)
    return np.concatenate([points[0], (points[0] - points[1:]).ravel()])


class Forecaster:
    def __init__(self) -> None:
        self.model = None
        if config.FORECAST_MODEL_PATH.exists():
            import joblib

            self.model = joblib.load(config.FORECAST_MODEL_PATH)
        else:
            log.warning("Pas de modèle de prédiction : lance python ml/train_forecast.py")

    def predict(self, ages: np.ndarray, values: np.ndarray, wind: float) -> list[dict]:
        """Une prévision par horizon. `ages` et `values` : les mesures des 2 dernières minutes."""
        features = window_features(ages, values)
        change = self.model.predict(features[None])[0].reshape(len(HORIZONS_MIN), len(CHANNELS))
        points = []
        for minutes, delta in zip(HORIZONS_MIN, change):
            point = {"minutes": minutes}
            for i, name in enumerate(CHANNELS):
                point[name] = round(float(np.clip(features[i] + delta[i], *LIMITS[name])), 1)
            level, _ = evaluate_rules(point["temperature"], point["humidity"], point["smoke"], wind=wind)
            points.append({**point, "level": level, "label": LABELS[level]})
        return points

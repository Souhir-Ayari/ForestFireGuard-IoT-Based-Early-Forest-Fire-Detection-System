"""Analyses de l'IA pour chaque capteur : prédiction du risque et comportement inhabituel.

Elles informent l'utilisateur, mais ne changent jamais le niveau de risque ni les alertes :
une erreur de l'IA ne doit pas pouvoir cacher un feu.
"""
import logging
import threading
from collections import deque
from datetime import datetime

import numpy as np

from .anomaly import AnomalyDetector
from .database import storage
from .forecast import CHANNELS, WINDOW_S, Forecaster

log = logging.getLogger(__name__)

MAX_GAP_S = 45  # après une coupure plus longue, on recommence la fenêtre de prédiction
CONFIRM = 3  # prévisions de suite avant d'afficher un avertissement


class SensorInsight:
    def __init__(self) -> None:
        self.detector = AnomalyDetector()
        self._recent: deque = deque()  # (heure en secondes, température, humidité, fumée)
        self._streak = 0

    def update(self, measurement: dict, forecaster: Forecaster) -> dict:
        anomaly = self.detector.update(measurement)
        return {
            "anomaly": anomaly,
            "learning_percent": self.detector.learning_percent,
            **self._forecast(measurement, forecaster),
        }

    def _forecast(self, measurement: dict, forecaster: Forecaster) -> dict:
        now = datetime.fromisoformat(measurement["timestamp"]).timestamp()
        if self._recent and now - self._recent[-1][0] > MAX_GAP_S:
            self._recent.clear()
        self._recent.append((now, *(measurement[name] for name in CHANNELS)))
        while now - self._recent[0][0] > WINDOW_S:
            self._recent.popleft()

        ready = now - self._recent[0][0] >= WINDOW_S - 20  # au plus une mesure toutes les 20 s
        if forecaster.model is None or not ready:
            self._streak = 0
            return {"forecast": [], "warning": None}
        data = np.array(self._recent)
        points = forecaster.predict(now - data[:, 0], data[:, 1:], measurement["wind"])
        worse = [p for p in points if p["level"] > measurement["risk"]["level"]]
        self._streak = self._streak + 1 if worse else 0
        warning = None
        if self._streak >= CONFIRM:
            level = max(p["level"] for p in worse)
            first = next(p for p in worse if p["level"] == level)
            warning = {key: first[key] for key in ("level", "label", "minutes")}
        return {"forecast": points, "warning": warning}


class Insights:
    def __init__(self, storage) -> None:
        self._lock = threading.Lock()
        self._forecaster = Forecaster()
        self._sensors: dict[str, SensorInsight] = {}
        self._last: dict[str, dict] = {}
        for m in reversed(storage.get_measurements(500)):  # réapprend après un redémarrage
            self._sensor(m["device_id"]).detector.update({"wind": 0, **m})

    def _sensor(self, device_id: str) -> SensorInsight:
        return self._sensors.setdefault(device_id, SensorInsight())

    def update(self, measurement: dict) -> None:
        device_id = measurement["device_id"]
        try:
            with self._lock:
                self._last[device_id] = self._sensor(device_id).update(measurement, self._forecaster)
        except Exception:  # l'IA ne doit jamais bloquer l'enregistrement ni les alertes
            log.exception("Analyse IA impossible pour %s", device_id)

    def get(self, device_id: str) -> dict | None:
        with self._lock:
            return self._last.get(device_id)


insights = Insights(storage)

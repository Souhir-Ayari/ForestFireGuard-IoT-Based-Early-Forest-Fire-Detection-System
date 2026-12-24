"""Historique résumé : une moyenne par minute et par capteur, pour les courbes 1 h / 24 h / 7 jours.

Relire toutes les mesures brutes coûterait trop cher (43 000 documents par capteur et par jour).
On garde donc un résumé par minute, rangé dans un document par capteur et par heure :
7 jours = 168 documents seulement.
"""
import logging
import threading
from datetime import datetime, timedelta, timezone

from .database import storage

log = logging.getLogger(__name__)

# période -> (durée totale, durée d'un point de la courbe)
PERIODS = {
    "1h": (timedelta(hours=1), timedelta(minutes=1)),
    "24h": (timedelta(hours=24), timedelta(minutes=10)),
    "7d": (timedelta(days=7), timedelta(hours=1)),
}


def summarize(items: list[dict]) -> dict:
    """Moyennes, mais maximum pour la fumée, la flamme et le risque : un pic ne doit pas disparaître."""
    def mean(key: str) -> float:
        return round(sum(i[key] for i in items) / len(items), 1)

    return {
        "temperature": mean("temperature"),
        "humidity": mean("humidity"),
        "wind": mean("wind"),
        "smoke": max(i["smoke"] for i in items),
        "flame": any(i["flame"] for i in items),
        "risk_level": max(i["risk_level"] for i in items),
    }


def _hour(t: datetime) -> str:
    return t.strftime("%Y%m%d%H")


class History:
    def __init__(self, storage) -> None:
        self._storage = storage
        self._lock = threading.Lock()
        self._current: dict[str, tuple[datetime, list[dict]]] = {}  # minute en cours

    def add(self, measurement: dict) -> None:
        minute = datetime.fromisoformat(measurement["timestamp"]).replace(second=0, microsecond=0)
        item = {k: measurement[k] for k in ("temperature", "humidity", "wind", "smoke", "flame")}
        item["risk_level"] = measurement["risk"]["level"]
        device_id = measurement["device_id"]
        with self._lock:
            current = self._current.get(device_id)
            if current and current[0] == minute:
                current[1].append(item)
                return
            self._current[device_id] = (minute, [item])
        if current:
            self._save(device_id, *current)

    def flush(self, now: datetime | None = None) -> None:
        """Enregistre les minutes terminées (toutes si `now` est vide, à l'arrêt du serveur)."""
        with self._lock:
            done = {
                device_id: current for device_id, current in self._current.items()
                if now is None or now - current[0] >= timedelta(minutes=1)
            }
            for device_id in done:
                del self._current[device_id]
        for device_id, current in done.items():
            self._save(device_id, *current)

    def _save(self, device_id: str, minute: datetime, items: list[dict]) -> None:
        try:
            self._storage.save_history(
                device_id, _hour(minute), minute.strftime("%M"), summarize(items)
            )
        except Exception:
            # Une courbe incomplète est moins grave qu'une mesure ou une alerte perdue
            log.exception("Résumé de l'historique non enregistré pour %s", device_id)

    def read(self, device_id: str, period: str, now: datetime | None = None) -> list[dict]:
        """Points de la courbe, du plus ancien au plus récent. Valeurs vides = aucune mesure."""
        now = now or datetime.now(timezone.utc)
        duration, step = PERIODS[period]
        origin = datetime(2020, 1, 1, tzinfo=timezone.utc)
        end = origin + ((now - origin) // step) * step  # début du point en cours
        start = end - duration + step

        hours, t = [], start.replace(minute=0)
        while t <= now:
            hours.append(t)
            t += timedelta(hours=1)
        saved = self._storage.load_history(device_id, [_hour(h) for h in hours])

        buckets: dict[int, list[dict]] = {}

        def put(minute: datetime, point: dict) -> None:
            index = (minute - start) // step
            if minute >= start:
                buckets.setdefault(index, []).append(point)

        for hour in hours:
            for minute, point in saved[_hour(hour)].items():
                put(hour + timedelta(minutes=int(minute)), point)
        with self._lock:
            current = self._current.get(device_id)
            if current:
                put(current[0], summarize(current[1]))

        return [
            {"timestamp": (start + i * step).isoformat(),
             **(summarize(buckets[i]) if i in buckets else {})}
            for i in range(duration // step)
        ]


history = History(storage)

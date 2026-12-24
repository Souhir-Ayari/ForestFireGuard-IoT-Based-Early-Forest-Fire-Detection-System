"""Météo officielle à l'endroit de chaque capteur, pour la comparer à ses mesures.

Source : OpenWeatherMap si OPENWEATHER_API_KEY est rempli dans server/.env,
sinon Open-Meteo, gratuit et sans clé.
"""
import logging
import threading
import time
from datetime import datetime, timezone

import requests

from . import config
from .anomaly import find_anomaly

log = logging.getLogger(__name__)

REFRESH_S = 600  # une nouvelle météo toutes les 10 min
RETRY_S = 60  # délai avant un nouvel essai après une erreur
CHECK_EVERY_S = 5  # délai maximal pour un capteur qui vient d'apparaître
TIMEOUT_S = 15
MAX_AGE_S = 3600  # une météo plus ancienne (panne d'Internet) ne sert plus de référence

_latest: dict[str, tuple[float, dict]] = {}  # capteur -> (heure de réception, météo)


def latest_weather(device_id: str) -> dict | None:
    received, weather = _latest.get(device_id, (0, None))
    return weather if weather and time.monotonic() - received < MAX_AGE_S else None


def _get(url: str, params: dict) -> dict:
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        # Sans le texte d'origine : il contient l'adresse, donc la clé
        raise RuntimeError(f"connexion impossible ({type(exc).__name__})") from None
    if r.status_code == 401:
        raise RuntimeError("clé refusée (une nouvelle clé peut mettre 2 h à être activée)")
    if not r.ok:
        raise RuntimeError(f"le service a répondu {r.status_code}")
    return r.json()


def fetch_openweathermap(lat: float, lng: float) -> dict:
    data = _get("https://api.openweathermap.org/data/2.5/weather", {
        "lat": lat, "lon": lng, "units": "metric", "appid": config.OPENWEATHER_API_KEY,
    })
    return {
        "source": "OpenWeatherMap",
        "temperature": data["main"]["temp"],
        "humidity": data["main"]["humidity"],
        "wind": round(data["wind"]["speed"] * 3.6, 1),  # m/s -> km/h
        "wind_direction": data["wind"].get("deg"),
    }


def fetch_open_meteo(lat: float, lng: float) -> dict:
    current = _get("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lng,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
    })["current"]
    return {
        "source": "Open-Meteo",
        "temperature": current["temperature_2m"],
        "humidity": current["relative_humidity_2m"],
        "wind": current["wind_speed_10m"],  # déjà en km/h
        "wind_direction": current.get("wind_direction_10m"),
    }


def compare(weather: dict, device: dict) -> dict:
    """Ajoute les écarts capteur - météo, sauf si le capteur est hors ligne (mesure trop ancienne)."""
    latest = device["last_measurement"] if device["status"] != "hors ligne" else None
    return {
        **weather,
        "temperature_gap": latest and round(latest["temperature"] - weather["temperature"], 1),
        "humidity_gap": latest and round(latest["humidity"] - weather["humidity"], 1),
        "anomaly": find_anomaly(latest, weather),
    }


class WeatherService:
    """Tâche de fond : garde en mémoire la météo de chaque capteur qui a une position GPS."""

    def __init__(self, registry, storage) -> None:
        self._registry = registry
        self._storage = storage
        self._next: dict[str, float] = {}  # prochain appel prévu, par capteur
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="weather", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def refresh(self, now: float) -> None:
        fetch = fetch_openweathermap if config.OPENWEATHER_API_KEY else fetch_open_meteo
        for device in self._registry.all():
            device_id = device["id"]
            if device["lat"] is None or device["lng"] is None or now < self._next.get(device_id, 0):
                continue
            self._next[device_id] = now + RETRY_S
            try:
                weather = fetch(device["lat"], device["lng"])
            except Exception as exc:
                log.warning("Météo indisponible pour %s : %s", device_id, exc)
                continue
            weather["fetched_at"] = datetime.now(timezone.utc).isoformat()
            self._next[device_id] = now + REFRESH_S
            _latest[device_id] = (time.monotonic(), weather)
            self._storage.save_weather({"device_id": device_id, **weather})

    def _run(self) -> None:
        while True:
            try:
                self.refresh(time.monotonic())
            except Exception:
                log.exception("Erreur pendant la mise à jour de la météo")
            if self._stop.wait(CHECK_EVERY_S):
                return

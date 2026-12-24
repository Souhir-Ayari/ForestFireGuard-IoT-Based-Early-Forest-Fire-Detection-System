"""Fiches des capteurs : création automatique, « vu pour la dernière fois » et capteurs hors ligne.

Les fiches sont gardées en mémoire et recopiées dans le stockage. `last_seen` change à chaque
mesure (toutes les 2 s) : on ne l'écrit dans la base qu'une fois par minute, pour ne pas
épuiser le quota gratuit d'écritures de Firestore.
"""
import logging
import math
import threading
import time
from datetime import datetime, timedelta, timezone

from . import config
from .alerts import create_alert
from .anomaly import find_anomaly
from .commands import commands
from .database import storage
from .history import history
from .insights import insights
from .weather import latest_weather

log = logging.getLogger(__name__)

ONLINE = "en ligne"
OFFLINE = "hors ligne"
MAINTENANCE = "maintenance"

SAVE_LAST_SEEN_EVERY = timedelta(seconds=60)

# Un GPS immobile varie de quelques mètres : en dessous de ce seuil, le capteur n'a pas bougé
GPS_MIN_MOVE_M = 20


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance approchée en mètres, suffisante à l'échelle d'une forêt."""
    dy = (lat2 - lat1) * 111_320
    dx = (lng2 - lng1) * 111_320 * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


class DeviceRegistry:
    def __init__(self, storage) -> None:
        self._storage = storage
        self._lock = threading.Lock()
        self._devices: dict[str, dict] = {d["id"]: d for d in storage.load_devices()}
        self._saved_at: dict[str, datetime] = {}
        self._last_measurement: dict[str, dict] = {}
        self._via: dict[str, str] = {}
        for m in storage.get_measurements(500):  # plus récent en premier
            self._last_measurement.setdefault(m["device_id"], m)

    def _save(self, device: dict) -> None:
        self._storage.save_device(device)
        self._saved_at[device["id"]] = _now()

    def _view(self, device: dict) -> dict:
        measurement = self._last_measurement.get(device["id"])
        online = device["status"] != OFFLINE
        return {
            **device,
            "last_measurement": measurement,
            "last_command": commands.last(device["id"]),
            "insight": insights.get(device["id"]) if online else None,
            "anomaly": find_anomaly(measurement, latest_weather(device["id"])) if online else None,
        }

    def all(self) -> list[dict]:
        with self._lock:
            return [self._view(d) for d in sorted(self._devices.values(), key=lambda d: d["id"])]

    def get(self, device_id: str) -> dict | None:
        with self._lock:
            device = self._devices.get(device_id)
            return self._view(device) if device else None

    def listens_to_mqtt(self, device_id: str) -> bool:
        """Faux pour un simulateur HTTP, qui ne peut pas recevoir de commande."""
        with self._lock:
            return self._via.get(device_id, "mqtt") == "mqtt"

    def create(self, data: dict) -> dict | None:
        """Crée une fiche. Renvoie None si elle existe déjà."""
        with self._lock:
            if data["id"] in self._devices:
                return None
            device = {**data, "status": OFFLINE, "last_seen": None, "configured": True}
            self._save(device)
            self._devices[device["id"]] = device
            return self._view(device)

    def update(self, device_id: str, changes: dict) -> dict | None:
        """Modifie une fiche. `maintenance` (vrai/faux) suspend ou reprend la surveillance."""
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                return None
            changes = dict(changes)
            maintenance = changes.pop("maintenance", None)
            updated = {**device, **changes, "configured": True}
            if maintenance:
                updated["status"] = MAINTENANCE
            elif maintenance is False and device["status"] == MAINTENANCE:
                updated["status"] = OFFLINE if self._is_silent(device, _now()) else ONLINE
            self._save(updated)
            self._devices[device_id] = updated
            return self._view(updated)

    def seen(self, measurement: dict, via: str) -> None:
        """À appeler à chaque mesure reçue. Crée la fiche si le capteur est inconnu."""
        device_id = measurement["device_id"]
        with self._lock:
            self._last_measurement[device_id] = measurement
            self._via[device_id] = via
            device = self._devices.get(device_id)
            must_save = False
            if device is None:
                device = {
                    "id": device_id, "name": device_id, "zone": None, "lat": None, "lng": None,
                    "installed_at": _now().date().isoformat(), "status": ONLINE,
                    "configured": False,
                }
                self._devices[device_id] = device
                must_save = True
                log.info("Nouveau capteur : %s (fiche à configurer)", device_id)
            elif device["status"] == OFFLINE:
                device["status"] = ONLINE
                must_save = True
                log.info("Capteur %s en ligne", device_id)
            must_save = self._update_position(device, measurement) or must_save
            device["last_seen"] = measurement["timestamp"]
            saved_at = self._saved_at.get(device_id)
            if must_save or saved_at is None or _now() - saved_at >= SAVE_LAST_SEEN_EVERY:
                self._save(device)

    @staticmethod
    def _update_position(device: dict, measurement: dict) -> bool:
        """Recopie la position GPS du capteur dans sa fiche. Renvoie vrai si elle a changé."""
        lat, lng = measurement.get("lat"), measurement.get("lng")
        if lat is None or lng is None:
            return False
        known = device["lat"] is not None and device["lng"] is not None
        if known and _distance_m(device["lat"], device["lng"], lat, lng) < GPS_MIN_MOVE_M:
            return False
        device["lat"], device["lng"] = lat, lng
        return True

    @staticmethod
    def _is_silent(device: dict, now: datetime) -> bool:
        if not device["last_seen"]:
            return True
        age = now - datetime.fromisoformat(device["last_seen"])
        return age.total_seconds() > config.OFFLINE_AFTER_S

    def mark_offline(self, now: datetime | None = None, mqtt_ready: bool = True) -> list[dict]:
        """Passe « hors ligne » les capteurs silencieux et crée une alerte (une seule fois).

        Si c'est le serveur qui a perdu MQTT (`mqtt_ready` faux), les capteurs MQTT ne sont
        pas en cause : on ne les juge pas.
        """
        now = now or _now()
        alerts = []
        with self._lock:
            for device in self._devices.values():
                if device["status"] != ONLINE or not self._is_silent(device, now):
                    continue
                if not mqtt_ready and self._via.get(device["id"], "mqtt") == "mqtt":
                    continue
                device["status"] = OFFLINE
                self._save(device)
                alerts.append(self._offline_alert(device, now))
        for alert in alerts:
            create_alert(self._storage, alert, self.get(alert["device_id"]))
            log.warning("ALERTE %s : %s", alert["device_id"], alert["message"])
        return alerts

    def _offline_alert(self, device: dict, now: datetime) -> dict:
        message = f"Capteur hors ligne : aucune mesure depuis plus de {config.OFFLINE_AFTER_S} s"
        last = self._last_measurement.get(device["id"])
        if last and last["risk"]["level"] > 0:
            message += f". Dernier risque connu : {last['risk']['label']}, capteur peut-être détruit par le feu"
        else:
            message += " (panne, batterie ou réseau)"
        return {
            "type": "hors_ligne",
            "device_id": device["id"],
            "timestamp": now.isoformat(),
            "level": None,
            "label": OFFLINE,
            "message": message,
        }


registry = DeviceRegistry(storage)


class OfflineMonitor:
    """Tâche de fond : vérifie régulièrement que chaque capteur donne des nouvelles."""

    def __init__(self, registry: DeviceRegistry, bridge) -> None:
        self._registry = registry
        self._bridge = bridge
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="offline-monitor", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def _mqtt_ready(self) -> bool:
        if self._bridge is None:
            return True
        since = self._bridge.connected_since
        return since is not None and time.monotonic() - since >= config.OFFLINE_AFTER_S

    def _run(self) -> None:
        # Au démarrage, on laisse aux capteurs le temps d'envoyer une première mesure
        if self._stop.wait(config.OFFLINE_AFTER_S):
            return
        while True:
            try:
                history.flush(now=_now())
                self._registry.mark_offline(mqtt_ready=self._mqtt_ready())
            except Exception:
                log.exception("Erreur pendant la vérification des capteurs")
            if self._stop.wait(config.OFFLINE_CHECK_EVERY_S):
                return

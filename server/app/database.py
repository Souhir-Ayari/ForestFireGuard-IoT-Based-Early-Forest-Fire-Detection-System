"""Couche stockage : Firebase Firestore, ou mémoire locale si Firebase n'est pas configuré.

Le stockage local permet de faire tourner et de tester tout le projet avant
d'avoir créé le projet Firebase et téléchargé la clé de service.
"""
import logging
import threading
import uuid
from collections import deque
from pathlib import Path

from . import config

log = logging.getLogger(__name__)


class LocalStorage:
    name = "local (mémoire)"

    def __init__(self, max_items: int = 2000) -> None:
        self._measurements: deque[dict] = deque(maxlen=max_items)
        self._alerts: deque[dict] = deque(maxlen=max_items)
        self._devices: dict[str, dict] = {}
        self._history: dict[tuple[str, str], dict[str, dict]] = {}  # (capteur, heure) -> minutes
        self._lock = threading.Lock()

    def save_measurement(self, data: dict) -> dict:
        with self._lock:
            data = {"id": uuid.uuid4().hex, **data}
            self._measurements.append(data)
            return data

    def get_measurements(self, limit: int = 50, device_id: str | None = None) -> list[dict]:
        with self._lock:
            items = [m for m in self._measurements if device_id in (None, m["device_id"])]
        return list(reversed(items[-limit:]))  # plus récent en premier

    def save_alert(self, data: dict) -> dict:
        with self._lock:
            data = {"id": uuid.uuid4().hex, **data}
            self._alerts.append(data)
            return data

    def get_alerts(
        self, limit: int = 50, device_id: str | None = None, status: str | None = None
    ) -> list[dict]:
        with self._lock:
            # Les alertes créées avant le suivi n'ont pas de statut : elles sont « nouvelles »
            items = [
                dict(a) for a in self._alerts
                if device_id in (None, a["device_id"])
                and status in (None, a.get("status", "nouvelle"))
            ]
        return list(reversed(items[-limit:]))

    def update_alert(self, alert_id: str, changes: dict) -> dict | None:
        with self._lock:
            for alert in self._alerts:
                if alert["id"] == alert_id:
                    alert.update(changes)
                    return dict(alert)
        return None

    def save_command(self, data: dict) -> None:
        """Rien à faire en local : la dernière commande est déjà gardée par CommandLog."""

    def save_weather(self, data: dict) -> None:
        """Rien à faire en local : la météo actuelle est déjà gardée par WeatherService."""

    def save_device(self, data: dict) -> None:
        with self._lock:
            self._devices[data["id"]] = dict(data)

    def load_devices(self) -> list[dict]:
        with self._lock:
            return [dict(d) for d in self._devices.values()]

    def save_history(self, device_id: str, hour: str, minute: str, point: dict) -> None:
        with self._lock:
            self._history.setdefault((device_id, hour), {})[minute] = point

    def load_history(self, device_id: str, hours: list[str]) -> dict[str, dict[str, dict]]:
        """{heure: {minute: résumé}} pour chaque heure demandée (vide s'il n'y a rien)."""
        with self._lock:
            return {h: dict(self._history.get((device_id, h), {})) for h in hours}


class FirebaseStorage(LocalStorage):
    """Écrit tout dans Firestore, et garde les données récentes en mémoire pour les lectures.

    Le dashboard interroge le serveur toutes les 2 s : relire Firestore à chaque fois
    épuiserait le quota gratuit (50 000 lectures par jour) en une vingtaine de minutes.
    Firestore n'est donc lu qu'une fois, au démarrage du serveur.
    """

    name = "firebase (firestore)"

    def __init__(self, credentials_path: str) -> None:
        super().__init__()
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(credentials_path))
        self._db = firestore.client()
        # Plus récent en premier dans Firestore, plus ancien en premier en mémoire
        self._measurements.extend(reversed(self._recent("measurements", 500, firestore)))
        self._alerts.extend(reversed(self._recent("alerts", 100, firestore)))

    def _recent(self, collection: str, limit: int, firestore) -> list[dict]:
        query = self._db.collection(collection).order_by(
            "timestamp", direction=firestore.Query.DESCENDING
        ).limit(limit)
        return [{"id": doc.id, **doc.to_dict()} for doc in query.stream()]

    def _write(self, collection: str, data: dict) -> dict:
        ref = self._db.collection(collection).document()
        ref.set(data)
        return {"id": ref.id, **data}

    def save_measurement(self, data: dict) -> dict:
        return super().save_measurement(self._write("measurements", data))

    def save_alert(self, data: dict) -> dict:
        return super().save_alert(self._write("alerts", data))

    def update_alert(self, alert_id: str, changes: dict) -> dict | None:
        with self._lock:
            known = any(a["id"] == alert_id for a in self._alerts)
        if not known:
            return None
        self._db.collection("alerts").document(alert_id).set(changes, merge=True)
        return super().update_alert(alert_id, changes)

    def save_command(self, data: dict) -> None:
        self._db.collection("commands").document(data["id"]).set(data)

    def save_weather(self, data: dict) -> None:
        self._write("weather", data)

    def save_device(self, data: dict) -> None:
        self._db.collection("devices").document(data["id"]).set(data)

    def load_devices(self) -> list[dict]:
        return [{**doc.to_dict(), "id": doc.id} for doc in self._db.collection("devices").stream()]

    def _history_ref(self, device_id: str, hour: str):
        return self._db.collection("history").document(f"{device_id}_{hour}")

    def save_history(self, device_id: str, hour: str, minute: str, point: dict) -> None:
        self.load_history(device_id, [hour])  # après un redémarrage : garder le début de l'heure
        # merge : ajoute cette minute sans effacer les autres
        self._history_ref(device_id, hour).set(
            {"device_id": device_id, "hour": hour, "minutes": {minute: point}}, merge=True
        )
        super().save_history(device_id, hour, minute, point)

    def load_history(self, device_id: str, hours: list[str]) -> dict[str, dict[str, dict]]:
        with self._lock:
            missing = [h for h in hours if (device_id, h) not in self._history]
        if missing:
            # Chaque heure n'est lue qu'une fois dans Firestore, puis reste en mémoire
            docs = self._db.get_all([self._history_ref(device_id, h) for h in missing])
            found = {d.id: d.to_dict()["minutes"] for d in docs if d.exists}
            with self._lock:
                for h in missing:
                    self._history.setdefault((device_id, h), found.get(f"{device_id}_{h}", {}))
        return super().load_history(device_id, hours)


def create_storage():
    if config.USE_FIREBASE:
        if Path(config.FIREBASE_CREDENTIALS).exists():
            try:
                return FirebaseStorage(config.FIREBASE_CREDENTIALS)
            except Exception:
                log.exception("Connexion Firebase impossible, repli sur le stockage local")
        else:
            log.warning("Clé Firebase introuvable (%s), repli sur le stockage local",
                        config.FIREBASE_CREDENTIALS)
    return LocalStorage()


storage = create_storage()

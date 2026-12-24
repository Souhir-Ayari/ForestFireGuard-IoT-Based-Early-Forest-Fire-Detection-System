"""Commandes envoyées aux ESP32 par MQTT, et confirmations reçues en retour."""
import logging
import threading
import uuid
from datetime import datetime, timezone

from .database import storage

log = logging.getLogger(__name__)

SENT = "envoyée"
DONE = "exécutée"
REFUSED = "refusée"


class CommandLog:
    def __init__(self, storage) -> None:
        self._storage = storage
        self._lock = threading.Lock()
        self._last: dict[str, dict] = {}  # dernière commande de chaque capteur

    def last(self, device_id: str) -> dict | None:
        with self._lock:
            command = self._last.get(device_id)
            return dict(command) if command else None

    def send(self, bridge, device_id: str, name: str, value: int | None, user: str | None) -> dict:
        command = {
            "id": uuid.uuid4().hex[:12],
            "device_id": device_id,
            "command": name,
            "value": value,
            "status": SENT,
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "sent_by": user,
            "ack_at": None,
        }
        with self._lock:  # avant l'envoi : la confirmation peut arriver très vite
            self._last[device_id] = command
        bridge.publish_command(device_id, {"id": command["id"], "command": name, "value": value})
        self._save(command)
        return dict(command)

    def acknowledge(self, device_id: str, command_id: str, ok: bool) -> None:
        with self._lock:
            command = self._last.get(device_id)
            if command is None or command["id"] != command_id:
                return  # confirmation d'une commande plus ancienne, ou inconnue
            command["status"] = DONE if ok else REFUSED
            command["ack_at"] = datetime.now(timezone.utc).isoformat()
        log.info("Commande %s %s par %s", command["command"], command["status"], device_id)
        self._save(command)

    def _save(self, command: dict) -> None:
        try:
            self._storage.save_command(dict(command))
        except Exception:
            log.exception("Commande non enregistrée dans la base")


commands = CommandLog(storage)

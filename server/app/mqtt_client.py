"""Client MQTT : reçoit les mesures de l'ESP32 (Wokwi) et lui renvoie le niveau de risque.

Topics (préfixe = MQTT_TOPIC_BASE) :
  <préfixe>/<device_id>/data  <- mesures JSON publiées par l'ESP32
  <préfixe>/<device_id>/risk  -> niveau de risque renvoyé par le serveur
  <préfixe>/<device_id>/cmd      -> commande pour l'ESP32 (voir commands.py)
  <préfixe>/<device_id>/cmd_ack  <- confirmation de l'ESP32
"""
import json
import logging
import time

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from . import config
from .commands import commands
from .models import MeasurementIn
from .service import process_measurement

log = logging.getLogger(__name__)


class MqttBridge:
    def __init__(self) -> None:
        self.connected_since: float | None = None  # horloge time.monotonic(), None = déconnecté
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    @property
    def connected(self) -> bool:
        return self.connected_since is not None

    def start(self) -> None:
        log.info("Connexion MQTT à %s:%s", config.MQTT_BROKER, config.MQTT_PORT)
        self.client.connect_async(config.MQTT_BROKER, config.MQTT_PORT, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected_since = None if reason_code.is_failure else time.monotonic()
        if self.connected:
            for kind in ("data", "cmd_ack"):
                client.subscribe(f"{config.MQTT_TOPIC_BASE}/+/{kind}")
            log.info("MQTT connecté, abonné à %s/+/data et cmd_ack", config.MQTT_TOPIC_BASE)
        else:
            log.error("Échec de connexion MQTT : %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected_since = None
        log.warning("MQTT déconnecté (%s)", reason_code)

    def publish_command(self, device_id: str, command: dict) -> None:
        self.client.publish(f"{config.MQTT_TOPIC_BASE}/{device_id}/cmd", json.dumps(command))

    def _on_message(self, client, userdata, msg):
        device_id, kind = msg.topic.split("/")[-2:]
        try:
            payload = json.loads(msg.payload)
            if not isinstance(payload, dict):
                raise ValueError("un objet JSON est attendu")
            if kind == "cmd_ack":
                commands.acknowledge(device_id, str(payload.get("id")), payload.get("ok") is True)
                return
            payload.setdefault("device_id", device_id)
            result = process_measurement(MeasurementIn(**payload), via="mqtt")
        except (ValueError, ValidationError) as exc:
            log.warning("Message MQTT invalide sur %s : %s", msg.topic, exc)
            return
        except Exception:
            log.exception("Erreur lors du traitement du message MQTT")
            return

        risk = result["risk"]
        response = json.dumps({"level": risk["level"], "label": risk["label"]})
        client.publish(f"{config.MQTT_TOPIC_BASE}/{result['device_id']}/risk", response)


bridge = MqttBridge() if config.MQTT_ENABLED else None

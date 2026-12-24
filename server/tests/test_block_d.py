import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests
from fastapi.testclient import TestClient

from app import config, main, notifications
from app.mqtt_client import MqttBridge
from app.notifications import Notifier, describe_error, format_alert

client = TestClient(main.app)


def send(device_id, **values):
    data = {"device_id": device_id, "temperature": 24, "humidity": 60, "smoke": 5, **values}
    assert client.post("/api/measurements", json=data).status_code == 201


def alerts_of(device_id, **params):
    return client.get("/api/alerts", params={"device_id": device_id, **params}).json()


# --- J10 : suivi des alertes ---

def test_alert_goes_through_the_three_states():
    send("follow-node", smoke=90)
    alert = alerts_of("follow-node")[0]
    assert alert["status"] == "nouvelle"
    url = f"/api/alerts/{alert['id']}"
    assert client.patch(url, json={"status": "vue"}).json()["status"] == "vue"
    r = client.patch(url, json={"status": "traitée", "comment": "Fausse alerte : barbecue"})
    assert r.json()["comment"] == "Fausse alerte : barbecue" and r.json()["updated_at"]
    assert alerts_of("follow-node", status="nouvelle") == []
    assert len(alerts_of("follow-node", status="traitée")) == 1


def test_invalid_alert_updates():
    assert client.patch("/api/alerts/inconnue", json={"status": "vue"}).status_code == 404
    assert client.patch("/api/alerts/x", json={"status": "bizarre"}).status_code == 422
    assert client.patch("/api/alerts/x", json={}).status_code == 422


# --- J11 : notifications ---

@pytest.fixture
def telegram(monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "SECRET")
    monkeypatch.setattr(config, "TELEGRAM_CHAT_ID", "1")
    sent = []
    monkeypatch.setattr(notifications, "send_telegram", sent.append)
    return sent


def alert(level=2, type_="risque", minutes=0, device="n"):
    when = datetime(2026, 12, 24, 12, tzinfo=timezone.utc) + timedelta(minutes=minutes)
    return {"type": type_, "device_id": device, "timestamp": when.isoformat(), "level": level,
            "label": "élevé", "message": "Risque élevé : flamme détectée", "temperature": 48.0,
            "humidity": 15.0, "smoke": 80.0, "flame": True, "wind": 20.0}


def test_only_serious_alerts_are_sent_and_not_too_often(telegram):
    n = Notifier()
    assert n.notify(alert(level=1), None) is False
    assert n.notify(alert(), None) is True
    assert n.notify(alert(minutes=3), None) is False  # anti-spam
    assert n.notify(alert(minutes=3, type_="hors_ligne"), None) is True  # autre type d'alerte
    assert n.notify(alert(minutes=3, device="m"), None) is True  # autre capteur
    assert n.notify(alert(minutes=6), None) is True
    n._queue.join()
    assert len(telegram) == 4


def test_message_contains_place_and_values():
    _, text = format_alert(alert(), {"name": "Capteur Sud", "zone": "Sud", "lat": 36.76, "lng": 8.685})
    for part in ("Capteur Sud", "Zone : Sud", "48.0 °C", "maps?q=36.76,8.685"):
        assert part in text


def test_disabled_without_keys():
    assert Notifier().notify(alert(), None) is False


def test_network_error_never_shows_the_token():
    exc = requests.ConnectionError("https://api.telegram.org/botSECRET/sendMessage")
    assert "SECRET" not in describe_error(exc)


# --- J12 : commandes à distance ---

@pytest.fixture
def bridge(monkeypatch):
    bridge = MqttBridge()
    bridge.connected_since = 0.0
    bridge.sent = []
    bridge.client = SimpleNamespace(publish=lambda topic, payload: bridge.sent.append((topic, payload)))
    monkeypatch.setattr(main, "bridge", bridge)
    return bridge


def mqtt_message(bridge, device_id, kind, data):
    bridge._on_message(bridge.client, None, SimpleNamespace(
        topic=f"{config.MQTT_TOPIC_BASE}/{device_id}/{kind}", payload=json.dumps(data).encode()))


def test_command_is_published_then_acknowledged(bridge):
    mqtt_message(bridge, "cmd-node", "data", {"temperature": 24, "humidity": 60, "smoke": 5})
    r = client.post("/api/devices/cmd-node/commands", json={"command": "interval", "value": 5})
    assert r.status_code == 202 and r.json()["status"] == "envoyée"
    topic, payload = bridge.sent[-1]
    assert topic == f"{config.MQTT_TOPIC_BASE}/cmd-node/cmd"
    assert json.loads(payload) == {"id": r.json()["id"], "command": "interval", "value": 5}

    mqtt_message(bridge, "cmd-node", "cmd_ack", {"id": "autre", "ok": True})
    assert client.get("/api/devices/cmd-node").json()["last_command"]["status"] == "envoyée"
    mqtt_message(bridge, "cmd-node", "cmd_ack", {"id": r.json()["id"], "ok": True})
    assert client.get("/api/devices/cmd-node").json()["last_command"]["status"] == "exécutée"


def test_command_errors(bridge):
    url = "/api/devices/{}/commands"
    assert client.post(url.format("inconnu"), json={"command": "test"}).status_code == 404
    send("http-node")  # simulateur HTTP : il n'écoute pas MQTT
    assert client.post(url.format("http-node"), json={"command": "test"}).status_code == 409
    mqtt_message(bridge, "cmd-node2", "data", {"temperature": 24, "humidity": 60, "smoke": 5})
    for body in ({"command": "exploser"}, {"command": "interval"}, {"command": "interval", "value": 60}):
        assert client.post(url.format("cmd-node2"), json=body).status_code == 422
    bridge.connected_since = None
    assert client.post(url.format("cmd-node2"), json={"command": "test"}).status_code == 503

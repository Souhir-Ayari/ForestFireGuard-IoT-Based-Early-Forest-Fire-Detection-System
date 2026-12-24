import os

os.environ["MQTT_ENABLED"] = "false"
os.environ["USE_FIREBASE"] = "false"

from datetime import datetime, timedelta, timezone  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.devices import registry  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def send(device_id, **values):
    data = {"device_id": device_id, "temperature": 24, "humidity": 60, "smoke": 5, **values}
    r = client.post("/api/measurements", json=data)
    assert r.status_code == 201


def later(seconds):
    return datetime.now(timezone.utc) + timedelta(seconds=seconds)


def offline_alerts(device_id):
    return [a for a in client.get("/api/alerts").json()
            if a["type"] == "hors_ligne" and a["device_id"] == device_id]


def test_unknown_device_is_created_automatically():
    send("auto-node")
    device = client.get("/api/devices/auto-node").json()
    assert device["status"] == "en ligne"
    assert device["configured"] is False
    assert device["last_seen"]
    assert device["last_measurement"]["temperature"] == 24


def test_create_then_update_device():
    body = {"id": "fiche-node", "name": "Test", "zone": "Nord", "lat": 36.79, "lng": 8.69}
    r = client.post("/api/devices", json=body)
    assert r.status_code == 201
    assert r.json()["status"] == "hors ligne" and r.json()["last_seen"] is None
    assert client.post("/api/devices", json=body).status_code == 409

    r = client.put("/api/devices/fiche-node", json={"zone": "Sud"})
    assert r.json()["zone"] == "Sud" and r.json()["name"] == "Test"
    assert client.put("/api/devices/inconnu", json={"zone": "Sud"}).status_code == 404
    assert client.get("/api/devices/inconnu").status_code == 404
    assert client.post("/api/devices", json={**body, "id": "a/b"}).status_code == 422


def test_silent_device_goes_offline_once_then_comes_back():
    send("silent-node")
    registry.mark_offline(now=later(20))
    assert client.get("/api/devices/silent-node").json()["status"] == "en ligne"

    registry.mark_offline(now=later(40))
    registry.mark_offline(now=later(50))
    assert client.get("/api/devices/silent-node").json()["status"] == "hors ligne"
    assert len(offline_alerts("silent-node")) == 1

    send("silent-node")
    assert client.get("/api/devices/silent-node").json()["status"] == "en ligne"


def test_offline_alert_mentions_last_known_risk():
    send("burnt-node", flame=True)
    registry.mark_offline(now=later(40))
    assert "élevé" in offline_alerts("burnt-node")[0]["message"]


def test_device_that_never_sent_anything_creates_no_alert():
    client.post("/api/devices", json={"id": "never-node", "name": "Jamais vu"})
    registry.mark_offline(now=later(40))
    assert offline_alerts("never-node") == []


def test_maintenance_disables_offline_alert():
    send("maint-node")
    client.put("/api/devices/maint-node", json={"maintenance": True})
    registry.mark_offline(now=later(40))
    send("maint-node")
    assert client.get("/api/devices/maint-node").json()["status"] == "maintenance"
    assert offline_alerts("maint-node") == []
    r = client.put("/api/devices/maint-node", json={"maintenance": False})
    assert r.json()["status"] == "en ligne"


def test_mqtt_devices_are_not_blamed_when_server_lost_mqtt():
    from app.models import MeasurementIn
    from app.service import process_measurement

    process_measurement(
        MeasurementIn(device_id="mqtt-node", temperature=24, humidity=60, smoke=5), via="mqtt"
    )
    registry.mark_offline(now=later(40), mqtt_ready=False)
    assert client.get("/api/devices/mqtt-node").json()["status"] == "en ligne"
    registry.mark_offline(now=later(40), mqtt_ready=True)
    assert client.get("/api/devices/mqtt-node").json()["status"] == "hors ligne"


def test_gps_position_is_copied_to_device():
    send("gps-node")
    assert client.get("/api/devices/gps-node").json()["lat"] is None
    send("gps-node", lat=36.795, lng=8.69)
    assert client.get("/api/devices/gps-node").json()["lat"] == 36.795
    send("gps-node", lat=36.79505, lng=8.69)  # 5 m : simple imprécision du GPS
    assert client.get("/api/devices/gps-node").json()["lat"] == 36.795
    send("gps-node", lat=36.80, lng=8.69)  # 550 m : le capteur a été déplacé
    assert client.get("/api/devices/gps-node").json()["lat"] == 36.80
    send("gps-node")  # mesure sans GPS : on garde la dernière position connue
    assert client.get("/api/devices/gps-node").json()["lat"] == 36.80

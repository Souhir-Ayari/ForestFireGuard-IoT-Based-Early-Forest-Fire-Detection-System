import os

os.environ["MQTT_ENABLED"] = "false"
os.environ["USE_FIREBASE"] = "false"

from datetime import datetime, timedelta, timezone  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.database import LocalStorage  # noqa: E402
from app.history import History  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
NOW = datetime(2026, 12, 24, 15, 30, 20, tzinfo=timezone.utc)


def measure(when, smoke=5, temperature=20, level=0):
    return {
        "device_id": "n", "timestamp": when.isoformat(), "temperature": temperature,
        "humidity": 50, "wind": 10, "smoke": smoke, "flame": False, "risk": {"level": level},
    }


def filled(points):
    return [p for p in points if "temperature" in p]


def test_minute_summary_keeps_smoke_peak():
    h = History(LocalStorage())
    h.add(measure(NOW, smoke=5, temperature=20))
    h.add(measure(NOW + timedelta(seconds=2), smoke=90, temperature=30, level=2))
    points = h.read("n", "1h", now=NOW + timedelta(seconds=5))
    assert len(points) == 60
    assert points[-1]["smoke"] == 90
    assert points[-1]["temperature"] == 25
    assert points[-1]["risk_level"] == 2
    assert len(filled(points)) == 1


def test_periods_and_flush():
    h = History(LocalStorage())
    for age in (timedelta(days=6), timedelta(hours=20), timedelta(minutes=30), timedelta(0)):
        h.add(measure(NOW - age))
    h.flush()
    assert [len(h.read("n", p, now=NOW)) for p in ("1h", "24h", "7d")] == [60, 144, 168]
    assert [len(filled(h.read("n", p, now=NOW))) for p in ("1h", "24h", "7d")] == [2, 3, 3]  # 7 j : 15 h 00 et 15 h 30 sont dans la même heure


def test_flush_saves_last_minute_of_a_silent_device():
    storage = LocalStorage()
    h = History(storage)
    h.add(measure(NOW))
    h.flush(now=NOW + timedelta(seconds=5))
    assert storage.load_history("n", ["2026122415"])["2026122415"] == {}
    h.flush(now=NOW + timedelta(minutes=2))
    assert "30" in storage.load_history("n", ["2026122415"])["2026122415"]


def test_history_and_device_alerts_routes():
    body = {"device_id": "hist-node", "temperature": 24, "humidity": 60, "smoke": 90}
    client.post("/api/measurements", json=body)
    points = client.get("/api/devices/hist-node/history", params={"period": "24h"}).json()
    assert points[-1]["smoke"] == 90 and points[0]["smoke"] is None
    assert client.get("/api/devices/hist-node/history?period=2d").status_code == 422
    assert client.get("/api/devices/inconnu/history").status_code == 404
    alerts = client.get("/api/alerts", params={"device_id": "hist-node"}).json()
    assert alerts and {a["device_id"] for a in alerts} == {"hist-node"}

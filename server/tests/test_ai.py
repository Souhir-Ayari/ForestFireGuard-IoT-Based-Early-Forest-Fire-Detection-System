import io
import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import camera, main
from app.anomaly import AnomalyDetector
from app.forecast import HORIZONS_MIN
from app.insights import SensorInsight
from app.models import MeasurementIn
from app.risk import evaluate_rules
from app.service import process_measurement
from app.spread import STEPS, simulate, spread

client = TestClient(main.app)
START = datetime(2026, 12, 24, tzinfo=timezone.utc)


def measure(seconds=0, temperature=24.0, humidity=60.0, smoke=5.0, wind=0.0):
    level, _ = evaluate_rules(temperature, humidity, smoke, wind=wind)
    return {"timestamp": (START + timedelta(seconds=seconds)).isoformat(), "temperature": temperature,
            "humidity": humidity, "smoke": smoke, "wind": wind, "risk": {"level": level}}


# --- Anomalies ---

@pytest.fixture
def trained():
    detector = AnomalyDetector()
    assert detector.learning_percent == 0
    assert all(detector.update(measure()) is None for _ in range(100))
    assert detector.learning_percent == 100
    return detector


@pytest.mark.parametrize("change, word", [
    ({"temperature": -40.0}, "température"), ({"humidity": 95.0}, "humidité"), ({"smoke": 25.0}, "fumée")])
def test_unusual_value_is_explained_after_three_measurements(trained, change, word):
    results = [trained.update(measure(**change)) for _ in range(3)]
    assert results[:2] == [None, None] and word in results[2]
    assert trained.update(measure()) is None  # retour à la normale


def test_small_variations_are_normal(trained):
    rng = np.random.default_rng(3)
    assert not any(trained.update(measure(temperature=24 + rng.uniform(-1, 1))) for _ in range(200))


# --- Prédiction ---

class StraightLine:
    """Faux modèle : la température monte de 6 °C par minute, l'humidité baisse de 8 %."""
    def predict(self, features):
        return np.array([[v for m in HORIZONS_MIN for v in (6 * m, -8 * m, 0)]])


def test_forecast_waits_for_data_then_warns():
    from app.forecast import Forecaster

    forecaster = Forecaster()
    forecaster.model = StraightLine()
    sensor = SensorInsight()
    results = [sensor.update(measure(t), forecaster) for t in range(0, 130, 5)]
    assert results[10]["forecast"] == [] and results[10]["warning"] is None
    last = results[-1]
    assert [p["minutes"] for p in last["forecast"]] == [1, 2, 3, 4, 5]
    assert last["forecast"][0]["temperature"] == 30.0
    # 54 °C et 20 % d'humidité dans 5 min : risque élevé
    assert last["warning"] == {"level": 2, "label": "élevé", "minutes": 5}
    # Après une coupure, on attend de nouveau 2 minutes
    assert sensor.update(measure(600), forecaster)["forecast"] == []


# --- Caméra ---

def photo(color=(90, 140, 80), **save):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buffer, save.pop("format", "JPEG"))
    return buffer.getvalue()


def test_model_gives_probabilities():
    result = camera.analyse(photo())
    assert math.isclose(sum(result["probabilities"].values()), 1, abs_tol=0.01)
    with pytest.raises(ValueError):
        camera.analyse(b"pas une image")


@pytest.mark.parametrize("scores, label, level", [
    ((0.9, 0.05, 0.05), "normal", 0), ((0.5, 0.2, 0.3), "normal", 0),
    ((0.1, 0.2, 0.7), "feu", 2), ((0.1, 0.7, 0.2), "fumée", 1)])
def test_photo_creates_an_alert_only_for_danger(monkeypatch, scores, label, level):
    class Session:
        def run(self, *_):
            return [np.array([scores])]

    monkeypatch.setattr(camera, "_model", Session)
    device = f"cam-{label}-{scores[0]}".replace("é", "e").replace(".", "")
    process_measurement(MeasurementIn(device_id=device, temperature=24, humidity=60, smoke=5))
    r = client.post(f"/api/devices/{device}/photo", content=photo())
    assert r.json()["label"] == label
    alerts = client.get("/api/alerts", params={"device_id": device}).json()
    assert [(a["type"], a["level"]) for a in alerts] == ([("camera", level)] if level else [])


def test_photo_errors(monkeypatch):
    process_measurement(MeasurementIn(device_id="cam-node", temperature=24, humidity=60, smoke=5))
    assert client.post("/api/devices/inconnu/photo", content=photo()).status_code == 404
    assert client.post("/api/devices/cam-node/photo", content=b"abc").status_code == 422
    monkeypatch.setattr(camera, "MAX_BYTES", 10)
    assert client.post("/api/devices/cam-node/photo", content=photo()).status_code == 413


# --- Propagation ---

def test_fire_goes_with_the_wind_and_dry_air():
    y, x = np.where(~np.isnan(simulate(wind=30, wind_from=270, humidity=20)))  # vent d'ouest
    middle = STEPS + 1
    assert x.max() - middle > 30 and middle - x.min() < 8
    assert np.isnan(simulate(30, 270, 95)).sum() > np.isnan(simulate(30, 270, 10)).sum()


def test_spread_reports_sensors_on_the_path():
    nord = {"id": "n", "name": "Nord", "lat": 36.8, "lng": 8.69}
    sud = {"id": "s", "name": "Sud", "lat": 36.79, "lng": 8.69}  # 1,1 km au sud
    assert [r["id"] for r in spread(nord, 40, 0, 20, [nord, sud])["reached"]] == ["s"]  # vent du nord
    assert spread(nord, 40, 180, 20, [nord, sud])["reached"] == []


def test_spread_route_needs_a_wind_direction():
    process_measurement(MeasurementIn(
        device_id="spread-node", temperature=30, humidity=30, smoke=5, wind=20, lat=36.7, lng=8.6))
    url = "/api/devices/spread-node/spread"
    assert client.get(url).status_code == 503
    assert client.get(url, params={"wind_from": 400}).status_code == 422
    data = client.get(url, params={"wind_from": 90}).json()
    assert data["cells"] and max(c[2] for c in data["cells"]) <= 60

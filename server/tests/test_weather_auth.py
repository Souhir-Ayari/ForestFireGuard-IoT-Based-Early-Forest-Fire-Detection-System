import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests
from fastapi.testclient import TestClient
from firebase_admin import auth as firebase_auth

from app import auth, config, main, weather
from app.models import MeasurementIn
from app.service import process_measurement

client = TestClient(main.app)


def seen(device_id, temperature=24, **values):
    process_measurement(MeasurementIn(
        device_id=device_id, temperature=temperature, humidity=60, smoke=5, **values))


def answer(data, status=200):
    return Mock(return_value=SimpleNamespace(status_code=status, ok=status < 400, json=lambda: data))


OPEN_METEO = {"current": {"temperature_2m": 12.0, "relative_humidity_2m": 70, "wind_speed_10m": 9.5}}


# --- J13 : météo ---

def test_weather_is_cached_and_anomaly_is_reported(monkeypatch):
    get = answer(OPEN_METEO)
    monkeypatch.setattr(requests, "get", get)
    url = "/api/devices/meteo-node/weather"
    assert client.get(url).status_code == 404
    seen("meteo-node", 24, lat=36.7, lng=8.6)
    assert client.get(url).status_code == 503
    now = time.monotonic()
    main.weather.refresh(now)
    calls = get.call_count
    main.weather.refresh(now + 300)
    assert get.call_count == calls  # moins de 10 min : pas de nouvel appel

    data = client.get(url).json()
    assert (data["temperature"], data["temperature_gap"], data["anomaly"]) == (12.0, 12.0, None)
    seen("meteo-node", 40, lat=36.7, lng=8.6)
    data = client.get(url).json()
    assert data["temperature_gap"] == 28.0 and "mesurée 40 °C, réelle 12 °C" in data["anomaly"]
    assert client.get("/api/devices/meteo-node").json()["anomaly"] == data["anomaly"]
    monkeypatch.setattr(weather, "MAX_AGE_S", 0)  # météo trop ancienne : plus de référence
    assert client.get("/api/devices/meteo-node").json()["anomaly"] is None


def test_no_comparison_with_an_offline_sensor():
    device = {"status": "hors ligne", "last_measurement": {"temperature": 40}}
    result = weather.compare({"temperature": 12, "humidity": 70}, device)
    assert result["temperature_gap"] is None and result["anomaly"] is None


def test_openweathermap_units_and_errors_without_key(monkeypatch):
    monkeypatch.setattr(config, "OPENWEATHER_API_KEY", "SECRET")
    monkeypatch.setattr(requests, "get", answer({"main": {"temp": 20, "humidity": 50}, "wind": {"speed": 10}}))
    assert weather.fetch_openweathermap(1, 2)["wind"] == 36.0
    monkeypatch.setattr(requests, "get", Mock(side_effect=requests.ConnectionError("...appid=SECRET")))
    with pytest.raises(RuntimeError) as error:
        weather.fetch_openweathermap(1, 2)
    assert "SECRET" not in str(error.value)


# --- J14 : connexion et rôles ---

@pytest.fixture
def secured(monkeypatch, tmp_path):
    """Connexion activée, avec un faux Firebase : le jeton « garde » donne le rôle garde, etc."""
    def verify(token, **_):
        if token == "faux":
            raise firebase_auth.InvalidIdTokenError("jeton invalide")
        return {"uid": f"uid-{token}", "email": f"{token}@ffg.test", **({"role": token} if token != "sans-role" else {})}

    monkeypatch.setattr(config, "AUTH_ENABLED", True)
    monkeypatch.setattr(config, "FIREBASE_WEB_API_KEY", "cle-web")
    monkeypatch.setattr(config, "LOCAL_KEY_FILE", tmp_path / "key")
    monkeypatch.setattr(firebase_auth, "verify_id_token", verify)
    auth.check_configuration(SimpleNamespace(name="firebase (firestore)"))


def as_(role):
    return {"Authorization": f"Bearer {role}"}


def test_every_route_needs_a_login_except_two(secured):
    public = {"/api/health", "/api/auth/config"}
    checked = 0
    for path, methods in main.app.openapi()["paths"].items():
        for method in methods:
            status = client.request(method, path.replace("{", "").replace("}", ""), json={}).status_code
            assert (status == 200) if path in public else (status == 401), (method, path, status)
            checked += 1
    assert checked >= 13


def test_invalid_token_and_account_without_role(secured):
    assert client.get("/api/devices", headers=as_("faux")).status_code == 401
    assert client.get("/api/devices", headers=as_("sans-role")).status_code == 403
    assert client.get("/api/devices", headers={"X-Local-Key": "faux"}).status_code == 401


def test_guard_follows_alerts_but_does_not_send_commands(secured):
    seen("auth-node", flame=True)
    alert = client.get("/api/alerts", params={"device_id": "auth-node"}, headers=as_("garde")).json()[0]
    r = client.patch(f"/api/alerts/{alert['id']}", json={"status": "vue"}, headers=as_("garde"))
    assert r.json()["updated_by"] == "garde@ffg.test"

    url = "/api/devices/auth-node"
    assert client.post(f"{url}/commands", json={"command": "test"}, headers=as_("garde")).status_code == 403
    assert client.put(url, json={"name": "x"}, headers=as_("garde")).status_code == 403
    # L'admin passe la barrière : le refus vient ensuite de MQTT, coupé pendant les tests
    assert client.post(f"{url}/commands", json={"command": "test"}, headers=as_("admin")).status_code in (409, 503)
    assert client.put(url, json={"name": "Nord"}, headers=as_("admin")).status_code == 200


def test_local_scripts_use_the_key_file(secured):
    assert client.get("/api/me", headers=auth.script_headers()).json()["role"] == "admin"


def test_server_refuses_to_start_without_firebase(secured):
    with pytest.raises(RuntimeError):
        auth.check_configuration(SimpleNamespace(name="local"))


# --- Page Administration ---

def test_role_change_applies_immediately(secured, monkeypatch):
    monkeypatch.setattr(auth.accounts, "_roles", {})
    saved = {}
    monkeypatch.setattr(firebase_auth, "get_user", lambda uid: SimpleNamespace(
        uid=uid, email="garde@ffg.test", custom_claims={"role": "garde"}))
    monkeypatch.setattr(firebase_auth, "set_custom_user_claims", saved.__setitem__)
    url = "/api/users/uid-garde/role"

    assert client.get("/api/users", headers=as_("garde")).status_code == 403
    assert client.put(url, json={"role": "admin"}, headers=as_("garde")).status_code == 403
    assert client.put("/api/users/uid-admin/role", json={"role": None}, headers=as_("admin")).status_code == 409
    assert client.put(url, json={"role": "chef"}, headers=as_("admin")).status_code == 422
    assert client.put(url, json={}, headers=as_("admin")).status_code == 422

    assert client.put(url, json={"role": None}, headers=as_("admin")).json()["role"] is None
    assert saved == {"uid-garde": {"role": None}}
    # Le jeton du garde dit encore « garde », mais l'accès est déjà retiré
    assert client.get("/api/devices", headers=as_("garde")).status_code == 403

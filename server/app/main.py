"""API FastAPI — couche serveur du projet ForestFireGuard.

Lancement : uvicorn app.main:app --reload   (depuis le dossier server/)
Documentation interactive : http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from . import camera, config, notifications
from .accounts import accounts
from .alerts import create_alert, update_alert
from .auth import check_configuration, current_user, require_admin
from .commands import commands
from .database import storage
from .devices import OfflineMonitor, registry
from .history import history
from .models import (
    AccountOut, Alert, AlertStatus, AlertUpdate, CameraResult, CommandIn, CommandOut, DeviceIn, DeviceOut, DeviceUpdate,
    HistoryPoint, MeasurementIn, MeasurementOut, Period, RoleUpdate,
    SpreadOut, User, WeatherOut,
)
from .mqtt_client import bridge
from .risk import LABELS, risk_model
from .service import process_measurement
from .spread import spread
from .weather import WeatherService, compare, latest_weather

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

weather = WeatherService(registry, storage)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Stockage : %s", storage.name)
    check_configuration(storage)
    log.info("Connexion des utilisateurs : %s", "activée" if config.AUTH_ENABLED else "désactivée")
    if bridge:
        bridge.start()
    monitor = OfflineMonitor(registry, bridge)
    monitor.start()
    if config.WEATHER_ENABLED:
        weather.start()
    yield
    if config.WEATHER_ENABLED:
        weather.stop()
    monitor.stop()
    if bridge:
        bridge.stop()
    history.flush()


app = FastAPI(
    title="ForestFireGuard API",
    description="Détection précoce des incendies de forêt (IoT + IA)",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "storage": storage.name,
        "mqtt": {
            "enabled": bridge is not None,
            "connected": bool(bridge and bridge.connected),
            "broker": config.MQTT_BROKER,
            "topic_base": config.MQTT_TOPIC_BASE,
        },
        "ai_model_loaded": risk_model.model is not None,
        "notifications": {
            "telegram": notifications.telegram_enabled(),
            "email": notifications.email_enabled(),
        },
    }


@app.get("/api/auth/config")
def auth_config():
    """Ce dont le dashboard a besoin pour afficher la page de connexion."""
    return {"enabled": config.AUTH_ENABLED, "api_key": config.FIREBASE_WEB_API_KEY}


# Toutes les routes ci-dessous demandent un utilisateur connecté (si AUTH_ENABLED=true)
router = APIRouter(dependencies=[Depends(current_user)])
ADMIN_ONLY = [Depends(require_admin)]


@router.get("/api/me", response_model=User)
def me(user: User = Depends(current_user)):
    return user


@router.post("/api/measurements", response_model=MeasurementOut, status_code=201, dependencies=ADMIN_ONLY)
def create_measurement(measurement: MeasurementIn):
    """Reçoit une mesure (HTTP). L'ESP32 peut aussi passer par MQTT."""
    return process_measurement(measurement)


@router.get("/api/measurements", response_model=list[MeasurementOut])
def list_measurements(limit: int = Query(50, ge=1, le=500), device_id: str | None = None):
    return storage.get_measurements(limit, device_id)


@router.get("/api/measurements/latest", response_model=MeasurementOut)
def latest_measurement(device_id: str | None = None):
    items = storage.get_measurements(1, device_id)
    if not items:
        raise HTTPException(404, "Aucune mesure reçue pour le moment")
    return items[0]


@router.get("/api/alerts", response_model=list[Alert])
def list_alerts(
    limit: int = Query(50, ge=1, le=500),
    device_id: str | None = None,
    status: AlertStatus | None = None,
):
    return storage.get_alerts(limit, device_id, status)


@router.patch("/api/alerts/{alert_id}", response_model=Alert)
def follow_alert(alert_id: str, changes: AlertUpdate, user: User = Depends(current_user)):
    """Suivi d'une alerte : nouvelle -> vue -> traitée, avec un commentaire facultatif."""
    updated = update_alert(storage, alert_id, changes.model_dump(exclude_none=True), user.email)
    if updated is None:
        raise HTTPException(404, "Alerte inconnue ou trop ancienne")
    return updated


@router.get("/api/devices", response_model=list[DeviceOut])
def list_devices():
    """Fiches des capteurs, avec leur état et leur dernière mesure."""
    return registry.all()


@router.get("/api/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: str):
    device = registry.get(device_id)
    if device is None:
        raise HTTPException(404, "Capteur inconnu")
    return device


@router.post("/api/devices", response_model=DeviceOut, status_code=201, dependencies=ADMIN_ONLY)
def create_device(device: DeviceIn):
    created = registry.create(device.model_dump(mode="json"))
    if created is None:
        raise HTTPException(409, "Ce capteur existe déjà (utiliser PUT pour le modifier)")
    return created


@router.put("/api/devices/{device_id}", response_model=DeviceOut, dependencies=ADMIN_ONLY)
def update_device(device_id: str, changes: DeviceUpdate):
    updated = registry.update(device_id, changes.model_dump(mode="json", exclude_none=True))
    if updated is None:
        raise HTTPException(404, "Capteur inconnu")
    return updated


@router.get("/api/devices/{device_id}/history", response_model=list[HistoryPoint])
def device_history(device_id: str, period: Period = "1h"):
    """Courbe résumée d'un capteur sur 1 h, 24 h ou 7 jours."""
    if registry.get(device_id) is None:
        raise HTTPException(404, "Capteur inconnu")
    return history.read(device_id, period)


@router.post("/api/devices/{device_id}/commands", response_model=CommandOut, status_code=202)
def send_command(device_id: str, command: CommandIn, user: User = Depends(require_admin)):
    """Envoie une commande à l'ESP32. Sa confirmation apparaît dans `last_command` du capteur."""
    if registry.get(device_id) is None:
        raise HTTPException(404, "Capteur inconnu")
    if not registry.listens_to_mqtt(device_id):
        raise HTTPException(409, "Capteur simulé par un script : il ne reçoit pas de commande")
    if bridge is None or not bridge.connected:
        raise HTTPException(503, "Serveur non connecté à MQTT")
    return commands.send(bridge, device_id, command.command, command.value, user.email)


@router.get("/api/devices/{device_id}/weather", response_model=WeatherOut)
def device_weather(device_id: str):
    """Météo officielle à l'endroit du capteur, comparée à sa dernière mesure."""
    device = registry.get(device_id)
    if device is None:
        raise HTTPException(404, "Capteur inconnu")
    if device["lat"] is None or device["lng"] is None:
        raise HTTPException(404, "Ce capteur n'a pas de position GPS")
    current = latest_weather(device_id)
    if current is None:
        raise HTTPException(503, "Météo pas encore disponible, nouvel essai dans une minute")
    return compare(current, device)


@router.post("/api/devices/{device_id}/photo", response_model=CameraResult)
async def analyse_photo(device_id: str, request: Request):
    """Cherche du feu ou de la fumée dans une photo (corps de la requête = le fichier image)."""
    device = registry.get(device_id)
    if device is None:
        raise HTTPException(404, "Capteur inconnu")
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > camera.MAX_BYTES:
            raise HTTPException(413, "Photo trop lourde (8 Mo au maximum)")
    return await run_in_threadpool(_photo_result, device, bytes(content))


def _photo_result(device: dict, content: bytes) -> dict:
    try:
        result = camera.analyse(content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if result["level"] == 0:
        return result
    percent = 100 * result["probabilities"][result["label"]]
    alert = create_alert(storage, {
        "type": "camera",
        "device_id": device["id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": result["level"],
        "label": LABELS[result["level"]],
        "message": f"Caméra : {result['label']} sur la photo (sûr à {percent:.0f} %)",
    }, device)
    return {**result, "alert_id": alert["id"]}


@router.get("/api/devices/{device_id}/spread", response_model=SpreadOut)
def fire_spread(device_id: str, wind_from: float | None = Query(None, ge=0, le=360)):
    """Simule la propagation d'un feu parti de ce capteur. `wind_from` : direction du vent en
    degrés (0 = nord) ; par défaut, celle de la météo officielle."""
    device = registry.get(device_id)
    if device is None:
        raise HTTPException(404, "Capteur inconnu")
    if device["lat"] is None or device["lng"] is None:
        raise HTTPException(404, "Ce capteur n'a pas de position GPS")
    latest = device["last_measurement"]
    if latest is None:
        raise HTTPException(404, "Ce capteur n'a encore envoyé aucune mesure")
    if wind_from is None:
        wind_from = (latest_weather(device_id) or {}).get("wind_direction")
    if wind_from is None:
        raise HTTPException(503, "Direction du vent inconnue : choisis-la dans la liste")
    return spread(device, latest["wind"], wind_from, latest["humidity"], registry.all())


@router.get("/api/users", response_model=list[AccountOut], dependencies=ADMIN_ONLY)
def list_accounts():
    if not config.AUTH_ENABLED:
        raise HTTPException(409, "La connexion est désactivée (AUTH_ENABLED=false)")
    return accounts.list()


@router.put("/api/users/{uid}/role", response_model=AccountOut)
def change_role(uid: str, change: RoleUpdate, user: User = Depends(require_admin)):
    """Change le rôle d'un compte. Rôle vide : le compte n'a plus accès au dashboard."""
    if not config.AUTH_ENABLED:
        raise HTTPException(409, "La connexion est désactivée (AUTH_ENABLED=false)")
    if uid == user.uid:
        raise HTTPException(409, "Tu ne peux pas changer ton propre rôle")

    from firebase_admin import auth

    try:
        return accounts.set_role(uid, change.role)
    except auth.UserNotFoundError:
        raise HTTPException(404, "Compte inconnu") from None


app.include_router(router)

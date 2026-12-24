"""Schémas de données (validation des mesures reçues)."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# Sert aussi d'identifiant de document Firestore et de topic MQTT : pas de « / » ni d'espace
DEVICE_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"


class MeasurementIn(BaseModel):
    """Mesure envoyée par un nœud ESP32. Les bornes correspondent aux capteurs."""

    device_id: str = Field(default="esp32-node-1", max_length=64, pattern=DEVICE_ID_PATTERN)
    temperature: float = Field(ge=-40, le=80, description="°C (plage du DHT22)")
    humidity: float = Field(ge=0, le=100, description="% d'humidité relative")
    smoke: float = Field(ge=0, le=100, description="Niveau de fumée/gaz en % (MQ-2)")
    flame: bool = Field(default=False, description="Flamme détectée par le capteur infrarouge")
    wind: float = Field(default=0, ge=0, le=100, description="Vitesse du vent en km/h (anémomètre)")
    lat: float | None = Field(default=None, ge=-90, le=90, description="Latitude (GPS)")
    lng: float | None = Field(default=None, ge=-180, le=180, description="Longitude (GPS)")


class Risk(BaseModel):
    level: int = Field(ge=0, le=2)  # 0 = faible, 1 = modéré, 2 = élevé
    label: str
    source: str  # "règles", "ia" ou "règles+ia"
    reasons: list[str] = []


class MeasurementOut(MeasurementIn):
    id: str | None = None
    timestamp: str
    risk: Risk


AlertStatus = Literal["nouvelle", "vue", "traitée"]


class Alert(BaseModel):
    id: str | None = None
    type: Literal["risque", "hors_ligne", "camera"] = "risque"
    device_id: str
    timestamp: str
    level: int | None = None  # vide pour une alerte « hors ligne »
    label: str
    message: str
    temperature: float | None = None
    humidity: float | None = None
    smoke: float | None = None
    flame: bool = False
    wind: float = 0
    status: AlertStatus = "nouvelle"
    comment: str | None = None
    updated_at: str | None = None
    updated_by: str | None = None  # adresse e-mail, si la connexion est activée


class AlertUpdate(BaseModel):
    status: AlertStatus
    comment: str | None = Field(default=None, max_length=500)


# Au-delà de 20 s, un capteur en bonne santé finirait par être déclaré « hors ligne »
INTERVAL_MIN_S, INTERVAL_MAX_S = 1, 20


class CommandIn(BaseModel):
    """Commande pour l'ESP32. `value` ne sert qu'à `interval` (secondes entre deux mesures)."""

    command: Literal["silence", "interval", "test", "reboot"]
    value: int | None = None

    @model_validator(mode="after")
    def check_value(self):
        if self.command != "interval":
            self.value = None
        elif self.value is None or not INTERVAL_MIN_S <= self.value <= INTERVAL_MAX_S:
            raise ValueError(f"interval : valeur entre {INTERVAL_MIN_S} et {INTERVAL_MAX_S} s")
        return self


class CommandOut(CommandIn):
    id: str
    device_id: str
    status: Literal["envoyée", "exécutée", "refusée"]
    sent_at: str
    sent_by: str | None = None
    ack_at: str | None = None


class DeviceIn(BaseModel):
    """Fiche d'un capteur."""

    id: str = Field(max_length=64, pattern=DEVICE_ID_PATTERN)
    name: str = Field(min_length=1, max_length=80)
    zone: str | None = Field(default=None, max_length=80)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    installed_at: date = Field(default_factory=date.today)


class DeviceUpdate(BaseModel):
    """Champs à modifier (les champs absents ne changent pas)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    zone: str | None = Field(default=None, max_length=80)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    installed_at: date | None = None
    maintenance: bool | None = Field(
        default=None, description="true : capteur en maintenance, pas d'alerte « hors ligne »"
    )


class ForecastPoint(BaseModel):
    minutes: int  # dans combien de minutes
    temperature: float
    humidity: float
    smoke: float
    level: int
    label: str


class ForecastWarning(BaseModel):
    level: int
    label: str
    minutes: int


class Insight(BaseModel):
    """Analyses de l'IA (voir insights.py)."""

    forecast: list[ForecastPoint]  # vide : moins de 2 minutes de mesures
    warning: ForecastWarning | None  # risque plus élevé prévu
    anomaly: str | None  # explication d'un comportement inhabituel
    learning_percent: int  # 100 : le comportement normal du capteur est appris


class DeviceOut(DeviceIn):
    status: Literal["en ligne", "hors ligne", "maintenance"]
    configured: bool  # faux : fiche créée automatiquement, à compléter
    last_seen: str | None = None
    last_measurement: MeasurementOut | None = None
    last_command: CommandOut | None = None
    insight: Insight | None = None  # vide si le capteur est hors ligne


Period = Literal["1h", "24h", "7d"]


class HistoryPoint(BaseModel):
    """Résumé des mesures d'un intervalle. Champs vides : aucune mesure pendant cet intervalle."""

    timestamp: str  # début de l'intervalle
    temperature: float | None = None
    humidity: float | None = None
    wind: float | None = None
    smoke: float | None = None  # maximum de l'intervalle
    flame: bool | None = None
    risk_level: int | None = None  # maximum de l'intervalle


class WeatherOut(BaseModel):
    source: str
    fetched_at: str
    temperature: float
    humidity: float
    wind: float  # km/h
    wind_direction: float | None = None  # degrés, d'où vient le vent (0 = nord)
    temperature_gap: float | None  # capteur - météo ; vide si le capteur est hors ligne
    abnormal_heat: bool


Role = Literal["admin", "garde"]


class User(BaseModel):
    uid: str | None = None
    email: str | None = None
    role: Role


class AccountOut(BaseModel):
    uid: str
    email: str | None = None
    role: Role | None = None  # vide : aucun accès


class RoleUpdate(BaseModel):
    role: Role | None


class CameraResult(BaseModel):
    label: Literal["normal", "fumée", "feu"]
    level: int
    probabilities: dict[str, float]
    alert_id: str | None = None


class SpreadReached(BaseModel):
    id: str
    name: str
    minutes: int


class SpreadOut(BaseModel):
    """Propagation simulée d'un feu (voir spread.py)."""

    lat: float
    lng: float
    wind: float
    wind_from: float
    humidity: float
    minutes: int
    cell_lat: float
    cell_lng: float
    cell_ha: float
    cells: list[tuple[int, int, float]]
    reached: list[SpreadReached]

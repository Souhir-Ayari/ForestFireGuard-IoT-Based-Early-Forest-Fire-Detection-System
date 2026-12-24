"""Schémas de données (validation des mesures reçues)."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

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


class Alert(BaseModel):
    id: str | None = None
    type: Literal["risque", "hors_ligne"] = "risque"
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


class DeviceOut(DeviceIn):
    status: Literal["en ligne", "hors ligne", "maintenance"]
    configured: bool  # faux : fiche créée automatiquement, à compléter
    last_seen: str | None = None
    last_measurement: MeasurementOut | None = None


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

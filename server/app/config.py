"""Configuration du serveur, lue depuis les variables d'environnement (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


# --- MQTT (communication avec l'ESP32 simulé dans Wokwi) ---
MQTT_ENABLED = _bool("MQTT_ENABLED", True)
MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
# Préfixe unique : le broker est public, il faut éviter les collisions avec d'autres projets.
MQTT_TOPIC_BASE = os.getenv("MQTT_TOPIC_BASE", "forestfireguard/souhir-ayari")

# --- Firebase (base de données) ---
USE_FIREBASE = _bool("USE_FIREBASE", False)
# Chemin relatif = relatif au dossier server/
FIREBASE_CREDENTIALS = str(BASE_DIR / os.getenv("FIREBASE_CREDENTIALS", "serviceAccountKey.json"))

# --- Connexion des utilisateurs (Firebase Authentication) ---
AUTH_ENABLED = _bool("AUTH_ENABLED", False)
# Clé Web du projet : publique, elle identifie le projet et ne donne aucun droit
FIREBASE_WEB_API_KEY = os.getenv("FIREBASE_WEB_API_KEY", "").strip()
LOCAL_KEY_FILE = BASE_DIR / ".local_key"

# --- Météo officielle (sans clé OpenWeatherMap : Open-Meteo) ---
WEATHER_ENABLED = _bool("WEATHER_ENABLED", True)
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "").strip()

# --- Capteurs hors ligne ---
OFFLINE_AFTER_S = int(os.getenv("OFFLINE_AFTER_S", "30"))  # silence maximal d'un capteur
OFFLINE_CHECK_EVERY_S = 10

# --- Notifications (désactivées si les valeurs sont vides) ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
EMAIL_USER = os.getenv("EMAIL_USER", "").strip()
# Gmail affiche le mot de passe d'application par groupes de 4 lettres : on retire les espaces
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "").replace(" ", "")
EMAIL_TO = os.getenv("EMAIL_TO", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))

# --- Modèles IA ---
MODEL_PATH = Path(os.getenv("MODEL_PATH", str(BASE_DIR / "ml" / "model.joblib")))
FORECAST_MODEL_PATH = BASE_DIR / "ml" / "forecast.joblib"
CAMERA_MODEL_PATH = BASE_DIR / "ml" / "camera.onnx"

# --- CORS (dashboard React) ---
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

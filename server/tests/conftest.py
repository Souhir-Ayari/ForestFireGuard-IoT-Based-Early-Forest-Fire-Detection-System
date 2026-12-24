"""Les tests ne doivent jamais utiliser les vrais réglages de server/.env (envois réels)."""
import os

os.environ["MQTT_ENABLED"] = "false"
os.environ["USE_FIREBASE"] = "false"
os.environ["WEATHER_ENABLED"] = "false"
os.environ["AUTH_ENABLED"] = "false"
for name in ("OPENWEATHER_API_KEY", "FIREBASE_WEB_API_KEY",
             "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "EMAIL_USER", "EMAIL_APP_PASSWORD", "EMAIL_TO"):
    os.environ[name] = ""

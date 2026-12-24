"""Les tests ne doivent jamais utiliser les vrais réglages de server/.env (envois réels)."""
import os

os.environ["MQTT_ENABLED"] = "false"
os.environ["USE_FIREBASE"] = "false"
for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "EMAIL_USER", "EMAIL_APP_PASSWORD", "EMAIL_TO"):
    os.environ[name] = ""

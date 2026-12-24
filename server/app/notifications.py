"""Notifications Telegram et e-mail pour les alertes élevées et les capteurs hors ligne.

Chaque canal est actif seulement si ses réglages sont dans server/.env (jamais sur GitHub).
L'envoi se fait dans un fil séparé : une connexion lente ne doit pas retarder les mesures.
"""
import logging
import queue
import smtplib
import threading
from datetime import datetime, timedelta
from email.message import EmailMessage

import requests

from . import config

log = logging.getLogger(__name__)

# Anti-spam : au maximum une notification par capteur et par type d'alerte pendant ce délai
MIN_INTERVAL = timedelta(minutes=5)
TIMEOUT_S = 15


def telegram_enabled() -> bool:
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)


def email_enabled() -> bool:
    return bool(config.EMAIL_USER and config.EMAIL_APP_PASSWORD and config.EMAIL_TO)


def send_telegram(text: str) -> None:
    r = requests.post(
        f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
        json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text}, timeout=TIMEOUT_S,
    )
    if not r.ok:
        # Pas de raise_for_status : son message contient l'adresse, donc le token
        raise RuntimeError(f"Telegram a répondu {r.status_code} : {r.json().get('description')}")


def send_email(subject: str, text: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.EMAIL_USER
    message["To"] = config.EMAIL_TO
    message.set_content(text)
    with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=TIMEOUT_S) as smtp:
        smtp.login(config.EMAIL_USER, config.EMAIL_APP_PASSWORD)
        smtp.send_message(message)


def describe_error(exc: Exception) -> str:
    """Texte d'erreur sans secret : les erreurs réseau de requests contiennent le token."""
    if isinstance(exc, requests.RequestException):
        return f"connexion impossible ({type(exc).__name__})"
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "adresse ou mot de passe d'application refusé"
    return str(exc) or type(exc).__name__


def format_alert(alert: dict, device: dict | None) -> tuple[str, str]:
    """(sujet, texte) du message."""
    device = device or {}
    name = device.get("name") or alert["device_id"]
    zone = device.get("zone")
    if alert["type"] == "hors_ligne":
        subject = f"⚠️ Capteur hors ligne : {name}"
    else:
        subject = f"🔥 ALERTE INCENDIE : {name}"
    lines = [subject, "", alert["message"], f"Capteur : {name} ({alert['device_id']})"]
    if zone:
        lines.append(f"Zone : {zone}")
    if alert.get("temperature") is not None:
        lines.append(
            f"Mesures : {alert['temperature']} °C, humidité {alert['humidity']} %, "
            f"fumée {alert['smoke']} %, vent {alert['wind']} km/h, "
            f"flamme {'détectée' if alert['flame'] else 'non détectée'}"
        )
    if device.get("lat") is not None and device.get("lng") is not None:
        lines.append(f"Carte : https://www.google.com/maps?q={device['lat']},{device['lng']}")
    local_time = datetime.fromisoformat(alert["timestamp"]).astimezone()
    lines.append(f"Heure : {local_time:%d/%m/%Y %H:%M:%S}")
    return subject, "\n".join(lines)


class Notifier:
    def __init__(self) -> None:
        self._last_sent: dict[tuple[str, str], datetime] = {}
        self._lock = threading.Lock()
        self._queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    def notify(self, alert: dict, device: dict | None) -> bool:
        """Met l'alerte en file d'envoi. Renvoie faux si elle n'est pas à notifier."""
        if not (telegram_enabled() or email_enabled()):
            return False
        if alert["type"] != "hors_ligne" and alert["level"] < 2:
            return False
        key = (alert["device_id"], alert["type"])
        now = datetime.fromisoformat(alert["timestamp"])
        with self._lock:
            last = self._last_sent.get(key)
            if last and now - last < MIN_INTERVAL:
                return False
            self._last_sent[key] = now
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="notifier", daemon=True)
                self._thread.start()
        self._queue.put(format_alert(alert, device))
        return True

    def _run(self) -> None:
        while True:
            subject, text = self._queue.get()
            if telegram_enabled():
                self._try("Telegram", send_telegram, text)
            if email_enabled():
                self._try("E-mail", send_email, subject, text)
            self._queue.task_done()

    @staticmethod
    def _try(channel: str, send, *args) -> None:
        try:
            send(*args)
            log.info("%s : notification envoyée", channel)
        except Exception as exc:
            log.error("%s : échec de l'envoi : %s", channel, describe_error(exc))


notifier = Notifier()

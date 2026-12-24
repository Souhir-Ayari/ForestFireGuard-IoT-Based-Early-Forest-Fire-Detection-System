"""Envoie un message de test par Telegram et par e-mail, selon les réglages de server/.env.

Si TELEGRAM_CHAT_ID est vide, affiche les chat_id des personnes qui ont écrit au bot.
Lancement (depuis server/) : python scripts/test_notifications.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

from app import config, notifications  # noqa: E402

TEXT = "✅ Test ForestFireGuard : les notifications fonctionnent."


def show_chat_ids() -> None:
    r = requests.get(
        f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getUpdates",
        timeout=notifications.TIMEOUT_S,
    )
    if not r.ok:
        raise RuntimeError(f"Telegram a répondu {r.status_code} : token incorrect ?")
    chats = {
        u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "")
        for u in r.json()["result"] if "message" in u
    }
    if not chats:
        print("  Aucun message reçu : ouvre ton bot dans Telegram, envoie-lui « bonjour », puis relance ce test.")
    for chat_id, name in chats.items():
        print(f"  Ajoute cette ligne dans server/.env ({name}) :\n  TELEGRAM_CHAT_ID={chat_id}")


def main() -> None:
    print("--- Telegram ---")
    try:
        if not config.TELEGRAM_BOT_TOKEN:
            print("  Non configuré (TELEGRAM_BOT_TOKEN vide dans server/.env).")
        elif not config.TELEGRAM_CHAT_ID:
            show_chat_ids()
        else:
            notifications.send_telegram(TEXT)
            print("  OK : message envoyé, regarde ton téléphone.")
    except Exception as exc:
        print(f"  ERREUR : {notifications.describe_error(exc)}")

    print("--- E-mail ---")
    try:
        if not notifications.email_enabled():
            print("  Non configuré (EMAIL_USER, EMAIL_APP_PASSWORD ou EMAIL_TO vide dans server/.env).")
        else:
            notifications.send_email("Test ForestFireGuard", TEXT)
            print("  OK : e-mail envoyé, regarde ta boîte (et les spams).")
    except Exception as exc:
        print(f"  ERREUR : {notifications.describe_error(exc)}")


if __name__ == "__main__":
    main()

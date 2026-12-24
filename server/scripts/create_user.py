"""Crée un compte du dashboard avec son rôle, ou change le rôle et le mot de passe d'un compte.

Lancement (depuis server/) : python scripts/create_user.py
"""
import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import firebase_admin  # noqa: E402
from firebase_admin import auth, credentials  # noqa: E402

from app import config  # noqa: E402
from app.auth import ROLES  # noqa: E402


def save_user(email: str, password: str, role: str) -> str:
    try:
        user = auth.get_user_by_email(email)
        auth.update_user(user.uid, password=password)
        action = "mis à jour"
    except auth.UserNotFoundError:
        user = auth.create_user(email=email, password=password)
        action = "créé"
    auth.set_custom_user_claims(user.uid, {"role": role})
    return action


def main() -> None:
    if not Path(config.FIREBASE_CREDENTIALS).exists():
        sys.exit(f"ERREUR : clé Firebase introuvable : {config.FIREBASE_CREDENTIALS}")
    firebase_admin.initialize_app(credentials.Certificate(config.FIREBASE_CREDENTIALS))

    role = input("Rôle (admin ou garde) : ").strip().lower()
    if role not in ROLES:
        sys.exit("ERREUR : écris admin ou garde.")
    email = input("Adresse e-mail du compte : ").strip()
    print("Mot de passe, 6 caractères minimum (il ne s'affiche pas pendant que tu écris).")
    password = getpass("Mot de passe : ")
    if len(password) < 6:
        sys.exit("ERREUR : mot de passe trop court.")
    if getpass("Encore une fois : ") != password:
        sys.exit("ERREUR : les deux mots de passe sont différents.")

    try:
        action = save_user(email, password, role)
    except auth.ConfigurationNotFoundError:
        sys.exit("ERREUR : active d'abord Authentication > E-mail/Mot de passe dans la console Firebase.")
    except Exception as exc:
        sys.exit(f"ERREUR : {exc}")
    print(f"\nOK : compte {action} : {email} (rôle {role})")


if __name__ == "__main__":
    main()

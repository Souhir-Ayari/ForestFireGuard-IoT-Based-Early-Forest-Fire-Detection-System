"""Connexion des utilisateurs (Firebase Authentication) et rôles.

  admin : tout
  garde : voir le dashboard et traiter les alertes

Le rôle est enregistré dans le compte Firebase par scripts/create_user.py. Un compte sans rôle
n'a aucun accès : avec Firebase, n'importe qui peut se créer un compte, mais pas se donner un rôle.
Si AUTH_ENABLED=false, tout le monde est admin (développement).
"""
import logging
import secrets

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .accounts import accounts
from .models import User

log = logging.getLogger(__name__)

ROLES = ("admin", "garde")
bearer = HTTPBearer(auto_error=False)


def check_configuration(storage) -> None:
    """Refuse de démarrer si la sécurité est demandée mais ne peut pas fonctionner."""
    if not config.AUTH_ENABLED:
        return
    if not storage.name.startswith("firebase"):
        raise RuntimeError("AUTH_ENABLED=true demande Firebase : vérifie USE_FIREBASE et la clé")
    if not config.FIREBASE_WEB_API_KEY:
        raise RuntimeError("AUTH_ENABLED=true mais FIREBASE_WEB_API_KEY est vide (voir docs/CONNEXION.md)")
    # Clé des scripts lancés sur ce PC (simulateur, création des fiches), renouvelée à chaque démarrage
    config.LOCAL_KEY_FILE.write_text(secrets.token_hex(32))


def script_headers() -> dict:
    """En-tête à ajouter par les scripts locaux à leurs appels API."""
    if config.AUTH_ENABLED and config.LOCAL_KEY_FILE.exists():
        return {"X-Local-Key": config.LOCAL_KEY_FILE.read_text().strip()}
    return {}


def _is_local_script(key: str | None) -> bool:
    if not key or not config.LOCAL_KEY_FILE.exists():
        return False
    expected = config.LOCAL_KEY_FILE.read_text().strip()
    return bool(expected) and secrets.compare_digest(key.encode(), expected.encode())


def current_user(
    token: HTTPAuthorizationCredentials | None = Depends(bearer),
    x_local_key: str | None = Header(None, include_in_schema=False),
) -> User:
    if not config.AUTH_ENABLED:
        return User(role="admin")
    if _is_local_script(x_local_key):
        return User(email="script local", role="admin")
    if token is None:
        raise HTTPException(401, "Connexion nécessaire")

    from firebase_admin import auth, exceptions

    try:
        # Tolère 10 s d'écart entre l'horloge de ce PC et celle de Google
        claims = auth.verify_id_token(token.credentials, clock_skew_seconds=10)
    except auth.CertificateFetchError:
        raise HTTPException(503, "Vérification impossible : pas d'accès à Google") from None
    except (ValueError, exceptions.FirebaseError) as exc:
        log.warning("Jeton refusé : %s", type(exc).__name__)
        raise HTTPException(401, "Session invalide ou expirée, reconnecte-toi") from None
    role = accounts.role(claims)
    if role not in ROLES:
        raise HTTPException(403, "Ce compte n'a pas de rôle : demande à l'administrateur")
    return User(uid=claims.get("uid"), email=claims.get("email"), role=role)


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Action réservée à l'administrateur")
    return user

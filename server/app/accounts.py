"""Comptes du dashboard : liste et rôles (enregistrés dans Firebase Authentication)."""
import threading


class Accounts:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # Un jeton déjà distribué garde l'ancien rôle jusqu'à une heure : les rôles lus ou
        # modifiés ici passent avant celui du jeton, pour qu'un changement soit immédiat.
        self._roles: dict[str, str | None] = {}

    def role(self, claims: dict) -> str | None:
        with self._lock:
            return self._roles.get(claims.get("uid"), claims.get("role"))

    def list(self) -> list[dict]:
        from firebase_admin import auth

        users = [
            {"uid": u.uid, "email": u.email, "role": (u.custom_claims or {}).get("role")}
            for u in auth.list_users().iterate_all()
        ]
        with self._lock:
            self._roles.update({u["uid"]: u["role"] for u in users})
        return sorted(users, key=lambda u: u["email"] or "")

    def set_role(self, uid: str, role: str | None) -> dict:
        from firebase_admin import auth

        user = auth.get_user(uid)
        auth.set_custom_user_claims(uid, {**(user.custom_claims or {}), "role": role})
        with self._lock:
            self._roles[uid] = role
        return {"uid": uid, "email": user.email, "role": role}


accounts = Accounts()

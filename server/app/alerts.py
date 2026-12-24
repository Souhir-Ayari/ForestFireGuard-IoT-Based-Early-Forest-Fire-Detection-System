"""Alertes : création, notification, et suivi « nouvelle » -> « vue » -> « traitée »."""
from datetime import datetime, timezone

from .notifications import notifier

NEW = "nouvelle"


def create_alert(storage, alert: dict, device: dict | None) -> dict:
    saved = storage.save_alert({**alert, "status": NEW, "comment": None, "updated_at": None, "updated_by": None})
    notifier.notify(saved, device)
    return saved


def update_alert(storage, alert_id: str, changes: dict, user: str | None) -> dict | None:
    """Renvoie None si l'alerte est inconnue."""
    return storage.update_alert(
        alert_id,
        {**changes, "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": user},
    )

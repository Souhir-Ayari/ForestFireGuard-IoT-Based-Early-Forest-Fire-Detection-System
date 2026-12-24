"""Crée (ou met à jour) les fiches des 3 capteurs de démonstration : nord, sud, est.

Le serveur doit être lancé. Les coordonnées sont approximatives, autour de la forêt
d'Aïn Draham (nord-ouest de la Tunisie).

Lancement (depuis server/) : python scripts/seed_devices.py
"""
import argparse
import sys

import requests

DEVICES = [
    {"id": "esp32-nord", "name": "Capteur Nord", "zone": "Nord", "lat": 36.7950, "lng": 8.6900},
    {"id": "esp32-sud", "name": "Capteur Sud", "zone": "Sud", "lat": 36.7600, "lng": 8.6850},
    {"id": "esp32-est", "name": "Capteur Est", "zone": "Est", "lat": 36.7770, "lng": 8.7200},
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    url = parser.parse_args().url + "/api/devices"

    try:
        for device in DEVICES:
            r = requests.post(url, json=device, timeout=15)
            action = "créée"
            if r.status_code == 409:  # la fiche existe déjà
                r = requests.put(f"{url}/{device['id']}", json=device, timeout=15)
                action = "mise à jour"
            r.raise_for_status()
            print(f"Fiche {action} : {device['name']} ({device['id']})")
    except requests.ConnectionError:
        sys.exit("ERREUR : serveur injoignable. Lance d'abord 1_lancer_serveur.bat.")


if __name__ == "__main__":
    main()

"""Simulateur de capteur : envoie des mesures au serveur sans passer par Wokwi.

Pratique pour tester le serveur et le dashboard, et pour la démonstration.

Exemples (depuis server/) :
  python scripts/simulate_sensor.py --scenario demo      # normal -> vigilance -> vent fort -> feu
  python scripts/simulate_sensor.py --scenario normal --count 20
  python scripts/simulate_sensor.py --mode mqtt --scenario fire
  python scripts/simulate_sensor.py --devices esp32-sud:demo,esp32-est:normal --loop
      # plusieurs capteurs en même temps, chacun avec son scénario, jusqu'à Ctrl+C
"""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seed_devices import DEVICES  # noqa: E402

# Position GPS des capteurs connus (nord, sud, est) ; les autres n'ont pas de GPS
GPS = {d["id"]: {"lat": d["lat"], "lng": d["lng"]} for d in DEVICES}

SCENARIOS = {
    # (température, humidité, fumée, flamme, vent en km/h) cibles
    "normal": (24, 60, 8, False, 10),
    "vigilance": (38, 25, 20, False, 12),
    "wind": (38, 25, 20, False, 45),  # vigilance + vent fort -> risque élevé
    "fire": (48, 15, 75, True, 20),
}


# Feu qui monte lentement, pour voir l'IA le prévoir : 3 min de calme, puis environ 5 min de montée
PROGRESSIVE = "progressif"


def progressive_fire(seconds: float) -> tuple:
    rise = 1 / (1 + math.exp(-(seconds - 330) / 45))
    return 26 + 28 * rise, 55 - 42 * rise, 8 + 70 * rise, rise > 0.95, 12


def reading(scenario: str, device_id: str, seconds: float = 0) -> dict:
    """`seconds` : temps écoulé depuis le lancement (scénario progressif)."""
    t, h, s, flame, w = progressive_fire(seconds) if scenario == PROGRESSIVE else SCENARIOS[scenario]
    return {
        "device_id": device_id,
        "temperature": round(t + random.uniform(-1.5, 1.5), 1),
        "humidity": round(min(100, max(0, h + random.uniform(-3, 3))), 1),
        "smoke": round(min(100, max(0, s + random.uniform(-3, 3))), 1),
        "flame": flame,
        "wind": round(min(100, max(0, w + random.uniform(-4, 4))), 1),
        **GPS.get(device_id, {}),
    }


def steps_for(scenario: str) -> list[str]:
    return ["normal", "vigilance", "wind", "fire"] if scenario == "demo" else [scenario]


def parse_devices(text: str, default_scenario: str) -> dict[str, list[str]]:
    """"esp32-sud:fire,esp32-est" -> {"esp32-sud": ["fire"], "esp32-est": [scénario par défaut]}"""
    devices = {}
    for item in text.split(","):
        device, _, scenario = item.strip().partition(":")
        scenario = scenario or default_scenario
        if not device or scenario not in (*SCENARIOS, "demo", PROGRESSIVE):
            raise ValueError(f"capteur ou scénario invalide : {item!r}")
        devices[device] = steps_for(scenario)
    return devices


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=[*SCENARIOS, "demo", PROGRESSIVE], default="demo")
    parser.add_argument("--count", type=int, default=10, help="mesures par scénario")
    parser.add_argument("--interval", type=float, default=2.0, help="secondes entre mesures")
    parser.add_argument("--mode", choices=["http", "mqtt"], default="http")
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--device", default="simulateur-1")
    parser.add_argument("--devices", help="plusieurs capteurs : id[:scénario],id[:scénario]...")
    parser.add_argument("--loop", action="store_true",
                        help="continuer sur le dernier scénario jusqu'à Ctrl+C")
    args = parser.parse_args()

    try:
        devices = parse_devices(args.devices or args.device, args.scenario)
    except ValueError as exc:
        parser.error(str(exc))

    if args.mode == "mqtt":
        import paho.mqtt.client as mqtt

        from app import config

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.connect(config.MQTT_BROKER, config.MQTT_PORT)
        client.loop_start()

        def send(data):
            topic = f"{config.MQTT_TOPIC_BASE}/{data['device_id']}/data"
            client.publish(topic, json.dumps(data)).wait_for_publish()
            return f"publié sur {topic}"
    else:
        import requests

        from app.auth import script_headers

        def send(data):
            r = requests.post(f"{args.url}/api/measurements", json=data,
                              headers=script_headers(), timeout=15)
            r.raise_for_status()
            return f"risque {r.json()['risk']['label']}"

    total = max(len(steps) for steps in devices.values()) * args.count
    tick = 0
    while args.loop or tick < total:
        for device, steps in devices.items():
            index = tick // args.count
            scenario = steps[min(index, len(steps) - 1)]  # le dernier scénario se prolonge
            if tick % args.count == 0 and index < len(steps):
                print(f"--- {device} : scénario {scenario} ---")
            data = reading(scenario, device, tick * args.interval)
            print(data, "->", send(data))
        tick += 1
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulateur arrêté.")

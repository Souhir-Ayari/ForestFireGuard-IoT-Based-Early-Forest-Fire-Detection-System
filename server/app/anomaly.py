"""Comportement anormal d'un capteur : ses mesures sont trop différentes de la météo réelle.

La météo officielle, au même endroit, sert de référence. Un capteur très éloigné de cette référence
est en panne, mal placé, ou bien il se passe quelque chose près de lui (un feu, par exemple).
Le vent n'est pas comparé : sous les arbres, il est normalement bien plus faible que la météo.
"""
MAX_TEMPERATURE_GAP = 15  # °C
MAX_HUMIDITY_GAP = 40  # points de % (l'humidité varie beaucoup d'un endroit à l'autre)


def find_anomaly(measurement: dict | None, weather: dict | None) -> str | None:
    """Explication de l'anomalie, ou None si tout est normal ou s'il n'y a rien à comparer."""
    if not measurement or not weather:
        return None
    problems = []
    for name, key, unit, limit in (
        ("température", "temperature", "°C", MAX_TEMPERATURE_GAP),
        ("humidité", "humidity", "%", MAX_HUMIDITY_GAP),
    ):
        if abs(measurement[key] - weather[key]) > limit:
            problems.append(
                f"{name} mesurée {measurement[key]:.0f} {unit}, réelle {weather[key]:.0f} {unit}"
            )
    return " ; ".join(problems) or None

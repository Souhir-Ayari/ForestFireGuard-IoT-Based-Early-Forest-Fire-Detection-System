"""Entraînement du modèle de prédiction (5 prochaines minutes) et comparaison honnête.

Les données sont simulées : des épisodes de 15 min (temps calme, réchauffement, départ de feu,
fumée passagère), avec le même bruit que les capteurs. Le modèle est comparé à deux méthodes sans IA :
  - « rien ne change » : la valeur future est la valeur actuelle ;
  - « ligne droite » : la tendance des 2 dernières minutes continue.

Lancement (depuis server/) : python ml/train_forecast.py
"""
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.forecast import CHANNELS, HORIZONS_MIN, WINDOW_S, window_features  # noqa: E402
from app.risk import evaluate_rules  # noqa: E402

EPISODE_S = 900
NOISE = np.array([1.5, 3, 3])  # erreur maximale de chaque mesure
KINDS = ["calme", "réchauffement", "feu", "fumée passagère"]


def episode(kind: str, rng) -> np.ndarray:
    """Évolution réelle (sans bruit) d'un capteur, une ligne par seconde."""
    t = np.arange(EPISODE_S)
    temp = rng.uniform(12, 38) + rng.uniform(-1, 1) * np.sin(t / rng.uniform(200, 600))
    hum = rng.uniform(25, 75) + rng.uniform(-2, 2) * np.sin(t / rng.uniform(200, 600))
    smoke = np.full(EPISODE_S, rng.uniform(0, 12))
    if kind == "réchauffement":
        temp = temp + rng.uniform(2, 8) * t / EPISODE_S
        hum = hum - rng.uniform(2, 15) * t / EPISODE_S
    elif kind == "feu":  # montée en S : lente, puis rapide, puis stable
        rise = 1 / (1 + np.exp(-(t - rng.uniform(200, 800)) / rng.uniform(25, 90)))
        temp = temp + rng.uniform(15, 40) * rise
        hum = hum - rng.uniform(0.4, 0.85) * hum * rise
        smoke = smoke + rng.uniform(40, 85) * rise
    elif kind == "fumée passagère":  # barbecue, brouillard : monte puis redescend, sans chaleur
        smoke = smoke + rng.uniform(15, 50) * np.exp(
            -0.5 * ((t - rng.uniform(200, 700)) / rng.uniform(40, 120)) ** 2)
    return np.column_stack([temp.clip(-40, 80), hum.clip(0, 100), smoke.clip(0, 100)])


def build(count: int, seed: int):
    """Exemples (entrées, changements réels, tendance en ligne droite)."""
    rng = np.random.default_rng(seed)
    X, Y, line, now = [], [], [], []
    future = np.array(HORIZONS_MIN) * 60
    for i in range(count):
        truth = episode(KINDS[i % len(KINDS)], rng)
        period = rng.choice([1, 2, 5, 10])  # réglable à distance sur l'ESP32
        for end in rng.integers(WINDOW_S, EPISODE_S - future[-1], size=8):
            ages = np.arange(0, WINDOW_S + 1, period)
            seen = truth[end - ages] + rng.uniform(-NOISE, NOISE, (len(ages), 3))
            X.append(window_features(ages, seen.clip([-40, 0, 0], [80, 100, 100])))
            Y.append((truth[end + future] - X[-1][:3]).ravel())
            slope = np.polyfit(-ages, seen, 1)[0]
            line.append((future[:, None] * slope).ravel())
            now.append(truth[end])
    return np.array(X), np.array(Y), np.array(line), np.array(now)


def highest_level(X: np.ndarray, change: np.ndarray) -> np.ndarray:
    values = X[:, None, :3] + change.reshape(len(X), len(HORIZONS_MIN), 3)
    return np.array([[evaluate_rules(*v)[0] for v in row] for row in values]).max(axis=1)


def main() -> None:
    X, Y, _, _ = build(1600, seed=1)
    X_test, Y_test, line, now = build(400, seed=2)  # d'autres épisodes, jamais vus

    model = RandomForestRegressor(
        n_estimators=60, max_depth=14, min_samples_leaf=5, max_features=0.5, n_jobs=-1, random_state=42
    ).fit(X, Y)
    model.n_jobs = 1  # plus rapide pour prédire une seule ligne

    current = np.array([evaluate_rules(*v)[0] for v in now])
    real = highest_level(X_test, Y_test)
    useful = current < 2  # prévoir un risque déjà élevé n'a pas d'intérêt
    print(f"{'Méthode':<18}{'Erreur moyenne à 5 min':<40}{'Risque élevé dans les 5 min'}")
    print(f"{'':<18}{'temp. °C':<12}{'humidité %':<14}{'fumée %':<14}{'détecté':<12}fausses alertes")
    for name, change in {
        "Rien ne change": np.zeros_like(Y_test), "Ligne droite": line, "IA": model.predict(X_test),
    }.items():
        error = np.abs(change - Y_test).reshape(-1, len(HORIZONS_MIN), len(CHANNELS))[:, -1].mean(axis=0)
        high = highest_level(X_test, change) == 2
        found = high[useful & (real == 2)].mean()
        false = high[useful & (real < 2)].mean()
        print(f"{name:<18}{error[0]:<12.1f}{error[1]:<14.1f}{error[2]:<14.1f}{found:<12.0%}{false:.1%}")

    joblib.dump(model, config.FORECAST_MODEL_PATH, compress=3)
    size = config.FORECAST_MODEL_PATH.stat().st_size / 1e6
    print(f"\nModèle sauvegardé dans {config.FORECAST_MODEL_PATH} ({size:.1f} Mo)")


if __name__ == "__main__":
    main()

"""Simulation de la propagation d'un feu qui partirait d'un capteur, pendant une heure.

Automate cellulaire : la forêt est une grille, et une case en feu peut allumer ses 8 voisines.
La probabilité augmente dans le sens du vent (formule d'Alexandridis et al., 2008) et avec l'air sec.
La simulation est rejouée 20 fois : une case est retenue si elle brûle dans au moins la moitié des cas.

C'est une ESTIMATION pédagogique : le relief, la végétation, les routes et les pompiers sont ignorés.
"""
import math

import numpy as np

STEPS = 40
MINUTES = 60
STEP_MIN = MINUTES / STEPS
RUNS = 20
NEIGHBOURS = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if (y, x) != (0, 0)]


def cell_size_m(wind: float) -> float:
    """Règle pratique : le front avance à environ 10 % de la vitesse du vent (une case par étape)."""
    return max(0.3, 0.1 * wind) * 1000 / 60 * STEP_MIN


def simulate(wind: float, wind_from: float, humidity: float) -> np.ndarray:
    """Minute d'arrivée du feu dans chaque case (nan : jamais). Ligne 0 au sud, colonne 0 à l'ouest."""
    rng = np.random.default_rng(0)
    dryness = float(np.clip(1.3 - 0.9 * humidity / 100, 0.4, 1.3))
    towards = math.radians(wind_from + 180)  # la météo donne la direction d'où vient le vent
    v = wind / 3.6
    chances = []
    for y, x in NEIGHBOURS:
        cos = (y * math.cos(towards) + x * math.sin(towards)) / math.hypot(y, x)
        chances.append(min(1.0, 0.58 * dryness * math.exp(v * (0.045 + 0.131 * (cos - 1)))))

    size = 2 * STEPS + 3  # une case de marge : le feu n'atteint jamais le bord
    middle = size // 2
    arrival = np.full((RUNS, size, size), np.inf)
    arrival[:, middle, middle] = 0
    burning = arrival == 0
    for step in range(1, STEPS + 1):
        lit = np.zeros_like(burning)
        for (y, x), chance in zip(NEIGHBOURS, chances):
            lit |= np.roll(burning, (y, x), axis=(1, 2)) & (rng.random(burning.shape) < chance)
        burning = lit & np.isinf(arrival)
        arrival[burning] = step * STEP_MIN
    # Rang RUNS/2 : la moitié des simulations ont brûlé la case à cette minute
    result = np.sort(arrival, axis=0)[RUNS // 2 - 1]
    return np.where(np.isinf(result), np.nan, result)


def spread(origin: dict, wind: float, wind_from: float, humidity: float, others: list[dict]) -> dict:
    arrival = simulate(wind, wind_from, humidity)
    cell = cell_size_m(wind)
    middle = arrival.shape[0] // 2
    cells = [
        [int(x) - middle, int(y) - middle, float(arrival[y, x])] for y, x in np.argwhere(~np.isnan(arrival))
    ]
    m_per_lng = 111_320 * math.cos(math.radians(origin["lat"]))
    reached = []
    for d in others:
        if d["id"] == origin["id"] or d["lat"] is None or d["lng"] is None:
            continue
        x = round((d["lng"] - origin["lng"]) * m_per_lng / cell) + middle
        y = round((d["lat"] - origin["lat"]) * 111_320 / cell) + middle
        if 0 <= x < arrival.shape[1] and 0 <= y < arrival.shape[0] and not np.isnan(arrival[y, x]):
            reached.append({"id": d["id"], "name": d["name"], "minutes": round(float(arrival[y, x]))})
    return {
        "lat": origin["lat"], "lng": origin["lng"],
        "wind": wind, "wind_from": wind_from, "humidity": humidity,
        "minutes": MINUTES,
        "cell_lat": cell / 111_320, "cell_lng": cell / m_per_lng,
        "cell_ha": cell * cell / 10_000,
        "cells": cells,  # [cases vers l'est, cases vers le nord, minute d'arrivée]
        "reached": sorted(reached, key=lambda r: r["minutes"]),
    }

"""Генератор больших смен: 30–200 точек, 3–15 машин из каталога типов (много одинаковых машин)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import random

TYPES = [(40, 30), (60, 45), (80, 60), (100, 80)]


def gen_big(rng, n, k):
    pts = [{"id": f"P{i:03d}", "fill_pct": rng.choice([40, 55, 70, 80, 85, 88, 92, 97]),
            "mass_kg": rng.randint(5, 40), "time_min": rng.randint(5, 30)} for i in range(1, n + 1)]
    veh = []
    for j in range(k):
        mm, tt = rng.choice(TYPES)
        veh.append({"id": f"V{j + 1:02d}", "mass_kg": mm, "time_min": tt})
    veh.sort(key=lambda v: (v["mass_kg"], v["time_min"]))
    for j, v in enumerate(veh):
        v["id"] = f"V{j + 1:02d}"
    return {"urgent_threshold_pct": 85, "vehicles": veh, "points": pts, "served": {}}


def fleet_size(rng, n):
    return rng.randint(3, min(15, max(3, n // 5)))

"""Оценка риска одного плана методом Монте-Карло.

Фактическое время заезда = план × L, L — логнормальная со средним 1 и коэффициентом вариации time_cv
(пробки задерживают сильнее, чем ускоряют); фактическая масса = оценка × U(1 − e; 1 + e).
Выполненные заезды известны точно. Считается вероятность, что каждая машина и весь парк
уложатся в оба лимита. Нужен только numpy.
"""
from __future__ import annotations

import math

import numpy as np


def plan_risk(points, vehicles, plan, served=None, scenarios=20000, seed=2026, time_cv=0.15,
              mass_rel_error=0.10, traffic_common_share=0.0):
    """points: {id: (масса, время)}; vehicles: {id: (лимит массы, лимит времени)};
    plan: {id машины: [id точек]}; served: {id машины: [id точек]} — известны точно."""
    served = served or {}
    rng = np.random.default_rng(seed)
    rand_ids = sorted({i for v, ids in plan.items() for i in ids if i not in set(served.get(v, []))})
    col = {i: n for n, i in enumerate(rand_ids)}
    n = len(rand_ids)
    s2 = math.log(1 + time_cv ** 2); s = math.sqrt(s2)
    z = math.sqrt(1 - traffic_common_share) * rng.standard_normal((scenarios, n)) \
        + math.sqrt(traffic_common_share) * rng.standard_normal((scenarios, 1))
    tm = np.exp(-s2 / 2 + s * z)
    mm = rng.uniform(1 - mass_rel_error, 1 + mass_rel_error, (scenarios, n))
    ok_all = np.ones(scenarios, bool)
    per = []
    for vid, (M, T) in vehicles.items():
        ids = plan.get(vid, [])
        fixed = [i for i in ids if i in set(served.get(vid, []))]
        rnd = [i for i in ids if i not in set(served.get(vid, []))]
        fm = sum(points[i][0] for i in fixed); ft = sum(points[i][1] for i in fixed)
        if rnd:
            cols = [col[i] for i in rnd]
            am = fm + mm[:, cols] @ np.array([points[i][0] for i in rnd], float)
            at = ft + tm[:, cols] @ np.array([points[i][1] for i in rnd], float)
        else:
            am = np.full(scenarios, float(fm)); at = np.full(scenarios, float(ft))
        okm = am <= M + 1e-9; okt = at <= T + 1e-9
        ok_all &= okm & okt
        per.append({"vehicle": vid, "p_mass_ok": float(okm.mean()), "p_time_ok": float(okt.mean()),
                    "p_ok": float((okm & okt).mean()),
                    "mass_kg_p95": float(np.percentile(am, 95)), "time_min_p95": float(np.percentile(at, 95)),
                    "limits": {"mass_kg": M, "time_min": T}})
    p = float(ok_all.mean())
    h = 1.96 * math.sqrt(max(p * (1 - p), 1e-12) / scenarios)
    cands = [(x["vehicle"], "mass", x["p_mass_ok"]) for x in per] + [(x["vehicle"], "time", x["p_time_ok"]) for x in per]
    weak = min(cands, key=lambda z: z[2]) if cands else None
    return {"p_all_ok": p, "ci95": [max(0.0, p - h), min(1.0, p + h)], "vehicles": per,
            "weakest": None if weak is None else {"vehicle": weak[0], "limit": weak[1], "p_ok": weak[2]},
            "model": {"scenarios": scenarios, "seed": seed, "time_cv": time_cv, "mass_rel_error": mass_rel_error,
                      "traffic_common_share": traffic_common_share, "served_known_exactly": True}}

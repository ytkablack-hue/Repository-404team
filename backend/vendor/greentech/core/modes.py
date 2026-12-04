"""Режимы распределения точек по машинам из кейса (сравнительный эксперимент).

  A — точки по порядку ID; каждая уходит первой машине (по номеру), которой хватает обоих остатков;
  B — последовательно: лучший рейс последней машины (для двух — V2), затем предыдущей по оставшимся точкам;
  C — совместная оптимизация всех машин (точная модель).

assign_A/B/C(free, caps) -> {id точки: индекс машины} — подставляются в Dispatcher (assign_fn);
mode_A/B/C(state) -> {id машины: [id точек]} — для эксперимента (выполненные заезды включены).
"""
from __future__ import annotations

from fractions import Fraction

from optimizer import greedy_baseline, optimize_fleet, parse_points, parse_vehicles

ZERO = Fraction(0)


def assign_A(free, caps):
    return greedy_baseline(free, caps)


def assign_B(free, caps):
    assign, left = {}, list(free)
    for k in reversed(range(len(caps))):
        only_k = [c if j == k else None for j, c in enumerate(caps)]
        a = optimize_fleet(left, only_k)
        assign.update(a)
        left = [p for p in left if p.id not in a]
    return assign


def assign_C(free, caps):
    return optimize_fleet(free, caps)


ASSIGN = {"A": assign_A, "B": assign_B, "C": assign_C}


def _prepare(state):
    pts = parse_points(state["points"], state.get("urgent_threshold_pct", 85))
    veh = parse_vehicles(state["vehicles"])
    by_id = {p.id: p for p in pts}
    served = state.get("served", {})
    caps = []
    for v in veh:
        done = [by_id[i] for i in served.get(v.id, [])]
        um = sum((p.mass for p in done), ZERO)
        ut = sum((p.time for p in done), ZERO)
        caps.append(None if um > v.mass_cap or ut > v.time_cap else (v.mass_cap - um, v.time_cap - ut))
    fixed = {i for ids in served.values() for i in ids}
    free = [p for p in pts if p.id not in fixed]
    return veh, caps, free, served


def _run(state, fn):
    veh, caps, free, served = _prepare(state)
    assign = fn(free, caps)
    return {v.id: sorted(list(served.get(v.id, [])) + [i for i, k in assign.items() if k == n])
            for n, v in enumerate(veh)}


def mode_A(state):
    return _run(state, assign_A)


def mode_B(state):
    return _run(state, assign_B)


def mode_C(state):
    return _run(state, assign_C)


RUNNERS = {"A": mode_A, "B": mode_B, "C": mode_C}

"""Эталон для больших смен: OR-Tools CP-SAT.

Модель: x[i,k] = 1, если точка i едет машиной k (создаётся, только если точка вообще помещается
в машину k); каждая точка не более одной машины; в каждой машине Σмасса ≤ лимит, Σвремя ≤ лимит.
Симметрия: у одинаковых машин (одинаковые лимиты) загрузка по массе не возрастает по номеру —
любой план можно так переставить, ничего не меняя в срочных, массе и времени.

solve_lex — по этапам, как в правилах кейса:
  1) максимум срочных → U (и доказанная верхняя граница UB);
  2) при срочных ≥ U максимум массы → M;
  3) при срочных ≥ U и массе ≥ M минимум времени.
  Решение каждого этапа подаётся подсказкой следующему. Возвращается статус каждого этапа.
solve_weighted — один прогон с одной целью: срочные·W_u + масса·W_m − время, веса сохраняют
  порядок критериев (W_m > Σвремени, W_u > Σмассы·W_m). Используется для «CP-SAT за 1 секунду».
Данные — целые числа (кг, минуты).
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import time

from ortools.sat.python import cp_model

STATUS = {cp_model.OPTIMAL: "оптимум доказан", cp_model.FEASIBLE: "найдено, не доказано",
          cp_model.INFEASIBLE: "нет решения", cp_model.UNKNOWN: "не найдено", cp_model.MODEL_INVALID: "ошибка модели"}


def _build(st):
    P, V = st["points"], st["vehicles"]
    thr = st.get("urgent_threshold_pct", 85)
    m = [int(p["mass_kg"]) for p in P]; t = [int(p["time_min"]) for p in P]
    u = [int(p["fill_pct"] >= thr) for p in P]
    M = [int(v["mass_kg"]) for v in V]; T = [int(v["time_min"]) for v in V]
    md = cp_model.CpModel()
    x = {(i, k): md.NewBoolVar(f"x{i}_{k}") for i in range(len(P)) for k in range(len(V))
         if m[i] <= M[k] and t[i] <= T[k]}
    for i in range(len(P)):
        md.AddAtMostOne([x[i, k] for k in range(len(V)) if (i, k) in x])
    load = []
    for k in range(len(V)):
        lm = sum(m[i] * x[i, k] for i in range(len(P)) if (i, k) in x)
        lt = sum(t[i] * x[i, k] for i in range(len(P)) if (i, k) in x)
        md.Add(lm <= M[k]); md.Add(lt <= T[k])
        load.append(lm)
    # симметрия одинаковых машин: загрузка по массе не возрастает
    groups = {}
    for k in range(len(V)):
        groups.setdefault((M[k], T[k]), []).append(k)
    for ks in groups.values():
        for a, b in zip(ks, ks[1:]):
            md.Add(load[a] >= load[b])
    U = sum(u[i] * v for (i, k), v in x.items())
    MS = sum(m[i] * v for (i, k), v in x.items())
    TM = sum(t[i] * v for (i, k), v in x.items())
    return md, x, U, MS, TM, (m, t, u)


def _solver(limit, workers):
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = limit
    s.parameters.num_workers = workers
    return s


def _extract(s, x):
    return {i: k for (i, k), v in x.items() if s.Value(v)}


def _hint(md, x, assign):
    md.ClearHints()
    for (i, k), v in x.items():
        md.AddHint(v, assign.get(i) == k)


def solve_lex(st, limits=(10, 10, 5), workers=2, hint=None):
    """hint — стартовое решение {индекс точки: машина} (например, план нейросети): ускоряет поиск."""
    t0 = time.perf_counter()
    md, x, U, MS, TM, (m, t, u) = _build(st)
    out = {"stages": []}
    if hint:
        _hint(md, x, hint)
    md.Maximize(U)
    s = _solver(limits[0], workers); r = s.Solve(md)
    if r not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    a = _extract(s, x); uv = int(s.ObjectiveValue())
    out["ub_urgent"] = int(s.BestObjectiveBound())
    out["stages"].append(STATUS[r])
    md.Add(U >= uv); md.Maximize(MS); _hint(md, x, a)
    s = _solver(limits[1], workers); r = s.Solve(md)
    if r in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        a = _extract(s, x)
    out["stages"].append(STATUS[r])
    mv = sum(m[i] for i in a)
    md.Add(MS >= mv); md.Minimize(TM); _hint(md, x, a)
    s = _solver(limits[2], workers); r = s.Solve(md)
    if r in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        a = _extract(s, x)
    out["stages"].append(STATUS[r])
    out["assign"] = a
    out["value"] = (sum(u[i] for i in a), sum(m[i] for i in a), sum(t[i] for i in a))
    out["proven"] = all(x == STATUS[cp_model.OPTIMAL] for x in out["stages"])
    out["sec"] = time.perf_counter() - t0
    return out


def solve_weighted(st, limit=1.0, workers=2):
    t0 = time.perf_counter()
    md, x, U, MS, TM, (m, t, u) = _build(st)
    Wm = sum(t) + 1; Wu = (sum(m) + 1) * Wm
    md.Maximize(Wu * U + Wm * MS - TM)
    s = _solver(limit, workers); r = s.Solve(md)
    a = _extract(s, x) if r in (cp_model.OPTIMAL, cp_model.FEASIBLE) else {}
    return {"assign": a, "value": (sum(u[i] for i in a), sum(m[i] for i in a), sum(t[i] for i in a)),
            "status": STATUS[r], "sec": time.perf_counter() - t0}

"""Независимый эталон для сравнительного эксперимента.

Намеренно НЕ импортирует optimizer.py: свой разбор чисел, свой перебор, своя проверка.
Для каждой свободной точки перебираются все варианты «пропустить / машина 1 / … / машина N»
((N+1)^n планов; для 2 машин и 8 точек это 6561 вариант).
Лучший план выбирается по критериям кейса: больше срочных, больше масса, меньше время.

Использование из кода:
    best = solve(state)              # {"metrics": (срочные, масса, время), "plan": {...}}
    problems = verify(state, plan)   # список нарушений лимитов и повторных назначений
Из командной строки:  python reference.py state.json
state: {"urgent_threshold_pct", "vehicles":[{id,mass_kg,time_min}], "points":[...], "served":{vid:[pid]}}
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import itertools
import json
import sys
from fractions import Fraction


def _q(x):
    return Fraction(str(x))


def _prep(state):
    thr = _q(state.get("urgent_threshold_pct", 85))
    pts = {p["id"]: (_q(p["mass_kg"]), _q(p["time_min"]), _q(p["fill_pct"]) >= thr) for p in state["points"]}
    veh = [(v["id"], _q(v["mass_kg"]), _q(v["time_min"])) for v in state["vehicles"]]
    served = {v: list(ps) for v, ps in state.get("served", {}).items()}
    return pts, veh, served


def metrics(state, plan):
    """plan: {vehicle_id: [point_id, ...]} -> (срочные, масса, время)."""
    pts, _, _ = _prep(state)
    ids = [p for ps in plan.values() for p in ps]
    return (sum(pts[i][2] for i in ids), sum((pts[i][0] for i in ids), Fraction(0)),
            sum((pts[i][1] for i in ids), Fraction(0)))


def verify(state, plan):
    """Нарушения: превышение лимита машиной (кроме случая, когда лимит превышен уже
    выполненными заездами и машине ничего не добавлено), повторное назначение,
    неизвестная точка, потерянный/перенесённый выполненный заезд, неизвестная машина."""
    pts, veh, served = _prep(state)
    vids = {v[0] for v in veh}
    problems, seen = [], {}
    for vid, ids in plan.items():
        if vid not in vids:
            problems.append(f"неизвестная машина {vid}")
        for i in ids:
            if i not in pts:
                problems.append(f"неизвестная точка {i}")
            if i in seen:
                problems.append(f"точка {i} назначена дважды ({seen[i]} и {vid})")
            seen[i] = vid
    for vid, ids in served.items():
        for i in ids:
            if i not in plan.get(vid, []):
                problems.append(f"выполненный заезд {i} машины {vid} потерян или перенесён")
    for vid, mcap, tcap in veh:
        ids = [i for i in plan.get(vid, []) if i in pts]
        m = sum((pts[i][0] for i in ids), Fraction(0))
        t = sum((pts[i][1] for i in ids), Fraction(0))
        only_served = set(ids) <= set(served.get(vid, []))
        if (m > mcap or t > tcap) and not only_served:
            problems.append(f"{vid}: {m} кг/{t} мин при лимите {mcap} кг/{tcap} мин")
    return problems


def solve(state):
    pts, veh, served = _prep(state)
    fixed = {i for ids in served.values() for i in ids}
    free = sorted(i for i in pts if i not in fixed)
    base_m = {v: sum((pts[i][0] for i in served.get(v, [])), Fraction(0)) for v, _, _ in veh}
    base_t = {v: sum((pts[i][1] for i in served.get(v, [])), Fraction(0)) for v, _, _ in veh}
    over = {v for v, mc, tc in veh if base_m[v] > mc or base_t[v] > tc}   # таким машинам новых заездов нет
    options = [None] + [v for v, _, _ in veh if v not in over]
    cap = {v: (mc, tc) for v, mc, tc in veh}

    best_score, best_plan, n_optimal = None, None, 0
    for combo in itertools.product(options, repeat=len(free)):
        m, t = dict(base_m), dict(base_t)
        ok = True
        for i, v in zip(free, combo):
            if v is None:
                continue
            m[v] += pts[i][0]; t[v] += pts[i][1]
            if m[v] > cap[v][0] or t[v] > cap[v][1]:
                ok = False
                break
        if not ok:
            continue
        plan = {v: sorted(served.get(v, []) + [i for i, w in zip(free, combo) if w == v]) for v, _, _ in veh}
        u, ms, ts = metrics(state, plan)
        score = (u, ms, -ts)
        if best_score is None or score > best_score:
            best_score, best_plan, n_optimal = score, plan, 1
        elif score == best_score:
            n_optimal += 1
    u, ms, nt = best_score
    return {"metrics": (u, ms, -nt), "plan": best_plan, "optimal_plans": n_optimal,
            "checked": (len(options)) ** len(free)}


def _f(x):
    return int(x) if isinstance(x, Fraction) and x.denominator == 1 else (float(x) if isinstance(x, Fraction) else x)


if __name__ == "__main__":
    st = json.load(open(sys.argv[1], encoding="utf-8"))
    r = solve(st)
    print(json.dumps({"metrics": [_f(x) for x in r["metrics"]], "plan": r["plan"],
                      "optimal_plans": r["optimal_plans"], "checked": r["checked"]}, ensure_ascii=False))

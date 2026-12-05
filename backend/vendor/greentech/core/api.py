"""Единая точка входа для backend. Все функции принимают и возвращают обычный JSON (dict / list / str / числа).

    from core import api            # или: sys.path.append("<repo>/core"); import api
    api.validate(shift)              # ошибки ввода с указанием поля
    api.plan(shift)                  # основной расчёт (точная модель, при необходимости — нейросеть v2)
    api.compare_modes(shift)         # режимы A, B, C на одном состоянии
    api.restore(shift)               # минимальное увеличение лимитов, чтобы вернуть срочную точку
    api.risk(shift, plan)            # Монте-Карло: вероятность уложиться в лимиты

Формат входа и выхода — INTEGRATION.md. Ни одна функция не бросает исключение на плохой ввод:
ответ {"ok": false, "errors": [{"field": ..., "message": ...}]}.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402

import time  # noqa: E402
from fractions import Fraction  # noqa: E402
from math import lcm  # noqa: E402

from modes import ASSIGN  # noqa: E402
from optimizer import (Dispatcher, InputError, SearchLimit, greedy_baseline, normalize_shift,  # noqa: E402
                       parse_points)
from restore import restore_options  # noqa: E402
from risk import plan_risk  # noqa: E402

API_VERSION = "1.0"
EXACT_DEADLINE_S = 0.3        # точная модель: если не уложилась — нейросеть
BIG_SHIFT_FREE_POINTS = 40    # больше свободных точек — сразу нейросеть (точный перебор не успеет)
FORCED_EXACT_DEADLINE_S = 10.0  # точная модель, выбранная вручную: ждём дольше, потом всё равно запасной путь
SOLVERS = ("auto", "exact", "nn", "heuristic")
NN_BUDGET_S = 1.0             # бюджет нейросети: генерация вариантов + доводка
RESTORE_MAX_FREE_POINTS = 25  # restore делает много точных пересчётов — только для небольших смен

REASON_TEXT = {
    "mass": "не хватает остатка по массе",
    "time": "не хватает остатка по времени",
    "alone_mass": "тяжелее остатка лимита массы даже без других новых точек",
    "alone_time": "дольше остатка лимита времени даже без других новых точек",
    "limit_exceeded": "лимит машины уже превышен выполненными заездами — новые заезды запрещены",
    "not_selected": "помещается, но приближённая модель её не взяла",
}


# ---------------------------------------------------------------- служебное

def _fail(errors):
    return {"ok": False, "api_version": API_VERSION, "errors": [{"field": f, "message": m} for f, m in errors]}


def _structure_errors(shift):
    """Проверки формы JSON до разбора значений."""
    if not isinstance(shift, dict):
        return [("shift", "ожидается объект JSON")]
    e = []
    if not isinstance(shift.get("points"), list):
        e.append(("points", "ожидается список точек"))
    elif any(not isinstance(p, dict) for p in shift["points"]):
        e.append(("points", "каждая точка — объект с полями id, fill_pct, mass_kg, time_min"))
    if "vehicles" in shift:
        if not isinstance(shift["vehicles"], list) or any(not isinstance(v, dict) for v in shift["vehicles"]):
            e.append(("vehicles", "ожидается список машин с полями id, mass_kg, time_min"))
    elif not isinstance(shift.get("limits"), dict):
        e.append(("vehicles", "нужен список машин vehicles (или limits для одной машины)"))
    thr = shift.get("urgent_threshold_pct", 85)
    if isinstance(thr, bool) or not isinstance(thr, (int, float)) or not 0 <= thr <= 100:
        e.append(("urgent_threshold_pct", "порог срочности — число от 0 до 100"))
    sv = shift.get("served", {})
    if not isinstance(sv, dict) or any(not isinstance(x, list) for x in sv.values()):
        e.append(("served", "ожидается объект {id машины: [id выполненных точек]}"))
    if e:
        return e
    vids = {str(v.get("id", "")).strip() for v in normalize_shift(shift)["vehicles"]}
    pids = {str(p.get("id", "")).strip() for p in shift["points"]}
    for vid, ids in sv.items():
        if ids and vid not in vids:
            e.append((f"served.{vid}", f"машины {vid} нет в смене"))
        for i in ids:
            if i not in pids:
                e.append((f"served.{vid}", f"точки {i} нет в смене"))
    return e


def _dispatcher(shift):
    sh = normalize_shift(dict(shift))
    return Dispatcher([dict(p) for p in sh["points"]], [dict(v) for v in sh["vehicles"]],
                      sh.get("urgent_threshold_pct", 85),
                      served={k: list(v) for k, v in (sh.get("served") or {}).items() if v})


def _summary(res):
    return {"vehicles": [{"id": v["id"], "selected": v["selected"], "mass_kg": v["mass_kg"], "time_min": v["time_min"]}
                         for v in res["vehicles"]],
            "selected": res["selected"], "urgent": res["urgent"], "mass_kg": res["mass_kg"], "time_min": res["time_min"]}


def _explain(res):
    for x in res["deferred"]:
        x["explanation"] = "; ".join(f"{vid}: " + ", ".join(REASON_TEXT[r] for r in rs) for vid, rs in x["blocked_by"].items())
    return res


def _prev_selected(previous_plan):
    if previous_plan is None:
        return None
    if isinstance(previous_plan, dict):
        if "selected" in previous_plan:
            return set(previous_plan["selected"])
        return {i for ids in previous_plan.values() for i in ids}
    return set(previous_plan)


# ---------------------------------------------------------------- нейросеть (загружается лениво)

_NN = {"pol": None, "error": None}


def _nn_policy():
    if _NN["pol"] is None and _NN["error"] is None:
        try:
            import torch  # noqa: F401
            from nn_planner import Shift, load_policy, rollout_fast
            pol = load_policy("v2")
            # прогрев: первый прогон PyTorch медленный (выделение памяти, ядра), делаем его заранее
            demo = {"urgent_threshold_pct": 85, "served": {},
                    "points": [{"id": f"P{i}", "fill_pct": 90 if i % 2 else 50, "mass_kg": 5 + i % 20, "time_min": 5 + i % 15}
                               for i in range(60)],
                    "vehicles": [{"id": f"V{j}", "mass_kg": 60, "time_min": 45} for j in range(6)]}
            rollout_fast(pol, Shift(demo), 8)
            _NN["pol"] = pol
        except Exception as e:  # нет torch или файла модели — работаем без нейросети
            _NN["error"] = f"{type(e).__name__}: {e}"
    return _NN["pol"]


def _nn_assign(budget):
    """assign_fn для Dispatcher: нейросеть v2 + доводка на свободных точках в пределах остатков."""
    def fn(free, caps):
        open_k = [k for k, c in enumerate(caps) if c]
        if not free or not open_k:
            return {}
        import torch
        from nn_planner import Shift, solve_budget
        sm = lcm(*[p.mass.denominator for p in free], *[caps[k][0].denominator for k in open_k])
        st = lcm(*[p.time.denominator for p in free], *[caps[k][1].denominator for k in open_k])
        sub = {"urgent_threshold_pct": 50, "served": {},
               "points": [{"id": p.id, "fill_pct": 100 if p.urgent else 0,
                           "mass_kg": int(p.mass * sm), "time_min": int(p.time * st)} for p in free],
               "vehicles": [{"id": f"K{k}", "mass_kg": int(c[0] * sm) if c else 0, "time_min": int(c[1] * st) if c else 0}
                            for k, c in enumerate(caps)]}
        torch.manual_seed(0)
        r = solve_budget(_nn_policy(), Shift(sub), budget)
        a = {free[i].id: k for i, k in r["assign"].items()}
        # страховка: точная проверка лимитов в дробях; при сбое — жадный режим A
        for k, c in enumerate(caps):
            ids = [p for p in free if a.get(p.id) == k]
            if ids and (c is None or sum(p.mass for p in ids) > c[0] or sum(p.time for p in ids) > c[1]):
                return greedy_baseline(free, caps)
        return a
    return fn


def _heuristic_assign(free, caps):
    """Запасной вариант без нейросети: режим A + быстрая доводка (только numpy)."""
    a = greedy_baseline(free, caps)
    try:
        from fast_ls import improve_fast
        open_k = [k for k, c in enumerate(caps) if c]
        if not free or not open_k or any(p.mass.denominator != 1 or p.time.denominator != 1 for p in free) \
                or any(c[0].denominator != 1 or c[1].denominator != 1 for c in caps if c):
            return a
        idx = {p.id: n for n, p in enumerate(free)}
        vec = [-1] * len(free)
        for i, k in a.items():
            vec[idx[i]] = k
        cap = [[int(c[0]), int(c[1])] if c else [0, 0] for c in caps]
        out, _ = improve_fast([int(p.mass) for p in free], [int(p.time) for p in free],
                              [int(p.urgent) for p in free], cap, vec)
        return {free[n].id: int(k) for n, k in enumerate(out) if k >= 0}
    except Exception:
        return a


# ---------------------------------------------------------------- публичные функции

def warmup() -> dict:
    """Загрузить и прогреть нейросеть заранее (вызывать при старте сервиса). Без этого первый расчёт
    крупной смены дольше на 2–5 с. Возвращает {"ok": bool, "nn_available": bool, "error": str|None, "calc_ms"}."""
    t0 = time.perf_counter()
    ok = _nn_policy() is not None
    return {"ok": True, "api_version": API_VERSION, "nn_available": ok, "error": _NN["error"],
            "calc_ms": round(1000 * (time.perf_counter() - t0), 1)}


def validate(shift: dict) -> dict:
    """Проверка ввода без расчёта плана. {"ok": true} или {"ok": false, "errors": [{field, message}]}."""
    try:
        e = _structure_errors(shift)
        if e:
            return _fail(e)
        d = _dispatcher(shift)
        d.assign_fn = lambda free, caps: {}          # только разбор и проверки, без оптимизации
        d.recalc()
        return {"ok": True, "api_version": API_VERSION, "errors": []}
    except InputError as ex:
        return _fail(ex.errors)
    except Exception as ex:
        return _fail([("shift", f"не удалось разобрать смену: {type(ex).__name__}: {ex}")])


def plan(shift: dict, previous_plan=None, solver: str = "auto") -> dict:
    """Основной расчёт. previous_plan — прошлый ответ plan() (или список ID), чтобы найти потерянные срочные.

    solver: auto — точная модель, при большой смене нейросеть (по умолчанию); exact — только точная
    (до 10 с, затем запасной путь); nn — сразу нейросеть; heuristic — сразу эвристика (режим A + доводка).
    """
    if solver not in SOLVERS:
        return {"ok": False, "errors": [{"field": "solver", "message": f"допустимо: {', '.join(SOLVERS)}"}]}
    v = validate(shift)
    if not v["ok"]:
        return v
    t0 = time.perf_counter()
    d = _dispatcher(shift)
    fixed = {i for ids in d.served.values() for i in ids}
    n_free = sum(1 for p in d.raw_points if str(p["id"]).strip() not in fixed)
    model, reason, optimal = "exact", "точная модель: полный перебор с отсечениями", True
    deadline = FORCED_EXACT_DEADLINE_S if solver == "exact" else EXACT_DEADLINE_S
    try:
        if solver in ("nn", "heuristic") or (solver == "auto" and n_free > BIG_SHIFT_FREE_POINTS):
            raise SearchLimit
        d.deadline_s = deadline
        res = d.recalc()
        reason += (f", выбрана вручную, уложилась в лимит {deadline:g} с" if solver == "exact"
                   else f", уложилась в {int(deadline * 1000)} мс")
    except SearchLimit:
        if solver in ("nn", "heuristic"):
            why = "выбрано вручную"
        elif solver == "auto" and n_free > BIG_SHIFT_FREE_POINTS:
            why = f"больше {BIG_SHIFT_FREE_POINTS} свободных точек ({n_free})"
        else:
            why = (f"точная модель не уложилась в {deadline:g} с" if solver == "exact"
                   else f"точная модель не уложилась в {int(deadline * 1000)} мс")
        d.deadline_s = None
        if solver != "heuristic" and _nn_policy() is not None:
            d.assign_fn = _nn_assign(NN_BUDGET_S)
            model, reason = "nn_v2", f"нейросеть v2 + доводка (бюджет {NN_BUDGET_S:g} с): {why}"
        else:
            d.assign_fn = _heuristic_assign
            model, reason = "heuristic", (f"режим A + доводка: {why}" if solver == "heuristic"
                                         else f"режим A + доводка: {why}; нейросеть недоступна ({_NN['error']})")
        optimal = False
        res = d.recalc()
    res = _explain(dict(res))
    out = {"ok": True, "api_version": API_VERSION, "model": model, "model_reason": reason,
           "optimal_guaranteed": optimal, "calc_ms": round(1000 * (time.perf_counter() - t0), 1), **res}
    prev = _prev_selected(previous_plan)
    if prev is not None:
        urgent = {p.id for p in parse_points(d.raw_points, d.threshold) if p.urgent}
        out["lost_urgent"] = sorted((prev - set(res["selected"])) & urgent)
    return out


def compare_modes(shift: dict) -> dict:
    """Режимы A (по порядку ID), B (сначала последняя машина), C (совместно — как plan) на одном состоянии."""
    v = validate(shift)
    if not v["ok"]:
        return v
    modes = {}
    for m in ("A", "B"):
        t0 = time.perf_counter()
        d = _dispatcher(shift); d.assign_fn = ASSIGN[m]
        modes[m] = {**_summary(d.recalc()), "calc_ms": round(1000 * (time.perf_counter() - t0), 1)}
    c = plan(shift)
    modes["C"] = {**_summary(c), "calc_ms": c["calc_ms"], "model": c["model"]}
    key = lambda x: (x["urgent"], x["mass_kg"], -x["time_min"])
    best = max(modes, key=lambda m: (key(modes[m]), m == "C"))
    for m, x in modes.items():
        x["loss_vs_C"] = {"urgent": modes["C"]["urgent"] - x["urgent"],
                          "mass_kg": round(modes["C"]["mass_kg"] - x["mass_kg"], 6),
                          "time_min": round(x["time_min"] - modes["C"]["time_min"], 6)}
    return {"ok": True, "api_version": API_VERSION, "modes": modes, "best": best,
            "description": {"A": "точки по порядку ID, каждая — первой машине, где хватает обоих лимитов",
                            "B": "сначала лучший рейс последней машины, затем предыдущей по оставшимся точкам",
                            "C": "совместная оптимизация всех машин (как plan)"}}


def restore(shift: dict, point_id: str | None = None, previous_plan=None) -> dict:
    """Минимальное увеличение лимитов одной машины, при котором срочная точка снова входит в оптимальный план.
    Какие точки разбирать: point_id; иначе потерянные относительно previous_plan; иначе все срочные вне плана."""
    v = validate(shift)
    if not v["ok"]:
        return v
    d = _dispatcher(shift)
    fixed = {i for ids in d.served.values() for i in ids}
    n_free = sum(1 for p in d.raw_points if str(p["id"]).strip() not in fixed)
    if n_free > RESTORE_MAX_FREE_POINTS:
        return _fail([("points", f"restore считается точно и доступен для смен до {RESTORE_MAX_FREE_POINTS} "
                                 f"свободных точек (сейчас {n_free})")])
    t0 = time.perf_counter()
    res = d.recalc()
    pts = {p.id: p for p in parse_points(d.raw_points, d.threshold)}
    if point_id is not None:
        if point_id not in pts:
            return _fail([("point_id", f"точки {point_id} нет в смене")])
        if point_id in fixed:
            return _fail([("point_id", f"точка {point_id} уже выполнена")])
        targets = [point_id]
    else:
        prev = _prev_selected(previous_plan)
        pool = (prev - set(res["selected"])) if prev is not None else {i for i in pts if i not in res["selected"]}
        targets = sorted(i for i in pool if i in pts and pts[i].urgent and i not in fixed)
    lim = {x["id"]: x for x in d.raw_vehicles}
    num = lambda x: int(x) if Fraction(x).denominator == 1 else float(x)
    out_points = []
    for pid in targets:
        o = restore_options(d, pid)
        if o.get("already_in_plan"):
            out_points.append({"id": pid, "already_in_plan": True, "vehicles": []})
            continue
        vs = []
        for gv in o["vehicles"]:
            vid = gv["vehicle"]; L = lim[vid]

            def opt(dm, dt, p):
                return {"add_mass_kg": num(dm), "add_time_min": num(dt),
                        "new_limits": {"mass_kg": num(Fraction(str(L["mass_kg"])) + dm),
                                       "time_min": num(Fraction(str(L["time_min"])) + dt)},
                        "plan": _summary(p)}
            one = {}
            for axis, name in (("time_only", "time_only"), ("mass_only", "mass_only")):
                x = gv[axis]
                if x["delta"] is None:
                    one[name] = None
                    one[name + "_reason"] = (f"невозможно: проверены все {x['checked']} точек излома; дальше набор "
                                             f"допустимых планов не меняется")
                else:
                    dm, dt = (0, x["delta"]) if axis == "time_only" else (x["delta"], 0)
                    one[name] = opt(dm, dt, x["plan"])
                    one[name]["checked_below"] = [{"add": num(c), "selected": p["selected"]} for c, p in x["below"]]
            vs.append({"vehicle": vid, **one,
                       "pareto": [opt(f["dm"], f["dt"], f["plan"]) for f in gv["pareto"]["front"]]})
        out_points.append({"id": pid, "already_in_plan": False, "vehicles": vs})
    return {"ok": True, "api_version": API_VERSION, "current": _summary(res), "points": out_points,
            "calc_ms": round(1000 * (time.perf_counter() - t0), 1),
            "note": "минимум по каждой машине отдельно; точка должна попасть в ОПТИМАЛЬНЫЙ план после полного пересчёта"}


def risk(shift: dict, plan_=None, scenarios: int = 20000, seed: int = 2026, time_cv: float = 0.15,
         mass_rel_error: float = 0.10, traffic_common_share: float = 0.0) -> dict:
    """Вероятность уложиться в лимиты при неточном времени (логнормальный разброс time_cv) и массе (±mass_rel_error).
    plan_ — ответ plan() или {id машины: [id точек]}; не задан — берётся plan(shift)."""
    v = validate(shift)
    if not v["ok"]:
        return v
    if plan_ is None:
        p = plan(shift); plan_ = p
    if isinstance(plan_, dict) and "vehicles" in plan_ and isinstance(plan_["vehicles"], list):
        pmap = {x["id"]: list(x["selected"]) for x in plan_["vehicles"]}
    elif isinstance(plan_, dict):
        pmap = {k: list(x) for k, x in plan_.items()}
    else:
        return _fail([("plan", "ожидается ответ plan() или {id машины: [id точек]}")])
    sh = normalize_shift(dict(shift))
    pts = {str(p["id"]).strip(): (float(p["mass_kg"]), float(p["time_min"])) for p in sh["points"]}
    veh = {str(x["id"]).strip(): (float(x["mass_kg"]), float(x["time_min"])) for x in sh["vehicles"]}
    errs = [(f"plan.{k}", f"машины {k} нет в смене") for k in pmap if k not in veh]
    errs += [(f"plan.{k}", f"точки {i} нет в смене") for k, ids in pmap.items() for i in ids if i not in pts]
    seen = {}
    for k, ids in pmap.items():
        for i in ids:
            if i in seen:
                errs.append((f"plan.{k}", f"точка {i} назначена дважды ({seen[i]} и {k})"))
            seen[i] = k
    if not (0 <= traffic_common_share <= 1 and time_cv >= 0 and 0 <= mass_rel_error < 1 and scenarios >= 100):
        errs.append(("parameters", "time_cv ≥ 0, 0 ≤ mass_rel_error < 1, 0 ≤ traffic_common_share ≤ 1, scenarios ≥ 100"))
    if errs:
        return _fail(errs)
    t0 = time.perf_counter()
    r = plan_risk(pts, veh, pmap, served=sh.get("served") or {}, scenarios=scenarios, seed=seed, time_cv=time_cv,
                  mass_rel_error=mass_rel_error, traffic_common_share=traffic_common_share)
    return {"ok": True, "api_version": API_VERSION, "plan": pmap, **r,
            "calc_ms": round(1000 * (time.perf_counter() - t0), 1)}

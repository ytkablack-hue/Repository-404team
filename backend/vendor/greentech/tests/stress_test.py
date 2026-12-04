"""Стресс-тест: Dispatcher (весь путь: ввод → выполненные заезды → смена лимитов → план)
против независимого полного перебора на тысячах случайных смен.

Перебор написан здесь заново и НЕ использует optimizer.py. Он реализует правило кейса целиком,
включая ничьи. Сравниваются ПОЛНЫЕ планы, где выполненные заезды входят в списки ID:
  1) больше срочных; 2) больше масса; 3) меньше суммарное время;
  4) меньше отсортированный список ID всех точек плана (сравнение строк по кодам символов);
  5) меньше вектор «номер машины» для этих ID (только чтобы при нескольких машинах ответ был однозначным).

Проверяется для каждой смены:
  · выбранные точки каждой машины совпадают с эталоном, то есть верны и ничьи;
  · срочные, масса и время по парку и по машинам; остатки; превышения; блокировка машин;
  · нет нарушений лимитов, кроме машин, где лимит превышен только выполненными заездами;
  · нет повторных назначений; выполненные заезды не потеряны и не перенесены;
  · заблокированной машине ничего не добавлено;
  · причины отложения каждой точки совпадают с независимо посчитанными.

Запуск:  python stress_test.py [число_смен=4000] [seed=1] [--ties] [--impl путь/к/optimizer.py]
         --ties — все смены из одинаковых точек с тесными лимитами: исход решает правило ничьей
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import importlib.util
import itertools
import json
import random
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).parent


def load_impl(path):
    spec = importlib.util.spec_from_file_location("impl_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["impl_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- независимый эталон

def Q(x):
    return Fraction(str(x))


def brute(state):
    thr = Q(state["urgent_threshold_pct"])
    P = {p["id"]: (Q(p["mass_kg"]), Q(p["time_min"]), Q(p["fill_pct"]) >= thr) for p in state["points"]}
    V = [(v["id"], Q(v["mass_kg"]), Q(v["time_min"])) for v in state["vehicles"]]
    vidx = {v[0]: n for n, v in enumerate(V)}
    served = state["served"]
    fixed = {i for ids in served.values() for i in ids}
    free = sorted(i for i in P if i not in fixed)
    used = {v: (sum((P[i][0] for i in served.get(v, [])), Fraction(0)),
                sum((P[i][1] for i in served.get(v, [])), Fraction(0))) for v, _, _ in V}
    blocked = {v for v, m, t in V if used[v][0] > m or used[v][1] > t}
    opts = [None] + [v for v, _, _ in V if v not in blocked]
    cap = {v: (m, t) for v, m, t in V}

    best, best_plan, keys3 = None, None, []
    for combo in itertools.product(opts, repeat=len(free)):
        plan = {v: list(served.get(v, [])) for v, _, _ in V}
        for i, v in zip(free, combo):
            if v is not None:
                plan[v].append(i)
        ok = True
        for v in opts[1:]:
            if (sum((P[i][0] for i in plan[v]), Fraction(0)) > cap[v][0]
                    or sum((P[i][1] for i in plan[v]), Fraction(0)) > cap[v][1]):
                ok = False
                break
        if not ok:
            continue
        owner = {i: v for v, ids in plan.items() for i in ids}
        ids = sorted(owner)
        key = (-sum(P[i][2] for i in ids), -sum((P[i][0] for i in ids), Fraction(0)),
               sum((P[i][1] for i in ids), Fraction(0)), ids, [vidx[owner[i]] for i in ids])
        keys3.append((key[:3], tuple(ids)))
        if best is None or key < best:
            best, best_plan = key, {v: sorted(x) for v, x in plan.items()}
    tied = [k for k in keys3 if k[0] == best[:3]]
    tie = "по алфавиту" if len({k[1] for k in tied}) > 1 else ("по номеру машины" if len(tied) > 1 else None)

    # ожидаемые причины отложения
    reasons = {}
    for i in free:
        if any(i in x for x in best_plan.values()):
            continue
        why = {}
        for v, mc, tc in V:
            if v in blocked:
                why[v] = ["limit_exceeded"]
                continue
            r = []
            if P[i][0] > mc - used[v][0]: r.append("alone_mass")
            if P[i][1] > tc - used[v][1]: r.append("alone_time")
            if not r:
                lm = sum((P[j][0] for j in best_plan[v]), Fraction(0))
                lt = sum((P[j][1] for j in best_plan[v]), Fraction(0))
                if lm + P[i][0] > mc: r.append("mass")
                if lt + P[i][1] > tc: r.append("time")
            why[v] = r
        reasons[i] = why
    return {"tie": tie, "plan": best_plan, "P": P, "V": V, "used": used, "blocked": blocked, "reasons": reasons}


# ---------------------------------------------------------------- генерация смен

ID_POOLS = [
    [f"P{i}" for i in range(1, 13)],                  # P10 < P2 по алфавиту — ловушка
    list("ABCDEFGHIJKL"),
    ["A", "AA", "AB", "B", "B1", "B10", "B2", "Z", "a", "b", "Ж", "Я"],   # префиксы, регистр, кириллица
]


def rand_value(rng, ties):
    if ties:
        return rng.choice([5, 5, 10, 10, 15])
    return rng.choice([rng.randint(1, 20), rng.randint(1, 20), round(rng.uniform(0.5, 20), 1)])


TIES_ONLY = "--ties" in sys.argv


def gen(rng):
    k = rng.choice([1, 2, 3])
    n = rng.randint(0, {1: 10, 2: 8, 3: 6}[k])
    ties = rng.random() < 0.5
    ids = rng.sample(rng.choice(ID_POOLS), n)
    thr = rng.choice([85, 85, 85, 50.5, 100])
    if TIES_ONLY or rng.random() < 0.35:     # «ловушка ничьих»: много одинаковых точек, исход решает алфавит
        thr = 85
        pts = [{"id": i, "fill_pct": rng.choice([90, 90, 50]), "mass_kg": rng.choice([5, 10]),
                "time_min": rng.choice([5, 10])} for i in ids]
    else:
        pts = [{"id": i, "fill_pct": rng.choice([0, 50, 84.9, 85, 85, 90, 100]) if thr == 85 else rng.choice([0, 50, 50.5, 70, 100]),
                "mass_kg": rand_value(rng, ties), "time_min": rand_value(rng, ties)} for i in ids]
    vehicles = [{"id": f"V{j + 1}", "mass_kg": rng.choice([0, rng.randint(5, 40), round(rng.uniform(5, 40), 1)]),
                 "time_min": rng.choice([rng.randint(5, 40), rng.randint(5, 40), 0])} for j in range(k)]
    if rng.random() < 0.25 and k > 1:   # парк одинаковых машин: проверка отсечения по симметрии
        same = {"mass_kg": rng.randint(10, 30), "time_min": rng.randint(10, 40)}
        vehicles = [{"id": f"V{j + 1}", **same} for j in range(k)]
    if TIES_ONLY:                # лимиты, при которых всё не влезает и приходится выбирать
        vehicles = [{"id": f"V{j + 1}", "mass_kg": rng.choice([10, 15, 20, 25]),
                     "time_min": rng.choice([10, 15, 20, 25])} for j in range(k)]
    return {"urgent_threshold_pct": thr, "vehicles": vehicles, "points": pts}


def scenario(rng, impl):
    """Строит Dispatcher одним из трёх способов и возвращает (dispatcher, категория)."""
    shift = gen(rng)
    d = impl.Dispatcher.from_shift(json.loads(json.dumps(shift)))
    cat = rng.choice(["без выполненных", "выполненные в пределах", "превышение лимита"])
    if cat == "без выполненных":
        if rng.random() < 0.5 and d.raw_vehicles:
            v = rng.choice(d.raw_vehicles)
            d.set_limits(v["id"], **{rng.choice(["mass_kg", "time_min"]): rng.randint(0, 40)})
        return d, cat
    planned = [i for v in d.result["vehicles"] for i in v["selected"]]
    if not planned:
        return d, "без выполненных"
    for pid in rng.sample(planned, rng.randint(1, len(planned))):
        d.mark_served(pid)
    owners = [v for v, ids in d.served.items() if ids]
    v = rng.choice(owners)
    P = {p["id"]: p for p in d.raw_points}
    um = sum(Q(P[i]["mass_kg"]) for i in d.served[v])
    ut = sum(Q(P[i]["time_min"]) for i in d.served[v])
    if cat == "превышение лимита":
        field, used = rng.choice([("mass_kg", um), ("time_min", ut)])
        new = max(Fraction(0), used - Q(rng.choice([0.5, 1, 3])))
        d.set_limits(v, **{field: float(new)})
        if not any(x["additions_blocked"] for x in d.result["vehicles"]):
            cat = "выполненные в пределах"     # вычитание упёрлось в ноль: превышения нет
    else:
        # снижаем лимит, но не ниже уже затраченного (включая равенство — «точно впритык»)
        field = rng.choice(["mass_kg", "time_min"])
        low = um if field == "mass_kg" else ut
        cur = Q(next(x[field] for x in d.raw_vehicles if x["id"] == v))
        new = rng.choice([low, low + (cur - low) / 2, cur]) if cur >= low else cur
        d.set_limits(v, **{field: float(new) if new.denominator != 1 else int(new)})
    return d, cat


# ---------------------------------------------------------------- сверка

def compare(d, impl):
    st = {"urgent_threshold_pct": d.threshold, "vehicles": d.raw_vehicles, "points": d.raw_points,
          "served": {k: list(v) for k, v in d.served.items()}}
    ref = brute(st)
    res = d.result
    P, V = ref["P"], ref["V"]
    errs = []
    got = {v["id"]: v for v in res["vehicles"]}

    def tot(ids):
        return (sum(P[i][2] for i in ids), sum((P[i][0] for i in ids), Fraction(0)), sum((P[i][1] for i in ids), Fraction(0)))

    # 1. полный план (включая ничьи); тип ошибки — по первому отличающемуся критерию для всего парка
    gall = sorted(i for g in res["vehicles"] for i in g["selected"])
    rall = sorted(i for ids in ref["plan"].values() for i in ids)
    (u1, m1, t1), (u2, m2, t2) = tot(gall), tot(rall)
    kind = ("срочные" if u1 != u2 else "масса" if m1 != m2 else "время" if t1 != t2
            else "ничья по алфавиту" if gall != rall else "ничья по номеру машины")
    for vid, ids in ref["plan"].items():
        if got[vid]["selected"] != ids:
            errs.append(("план", kind, f"{vid}: получили {got[vid]['selected']}, эталон {ids}"))
    # 2. итоги
    allref = [i for ids in ref["plan"].values() for i in ids]
    u, m, t = tot(allref)
    for name, a, b in (("срочные", res["urgent"], u), ("масса", Q(res["mass_kg"]), m), ("время", Q(res["time_min"]), t)):
        if a != b:
            errs.append(("итоги", name, f"парк: {a} vs {b}"))
    for vid, mc, tc in V:
        g = got[vid]
        u, m, t = tot(g["selected"])
        if (g["urgent"], Q(g["mass_kg"]), Q(g["time_min"])) != (u, m, t):
            errs.append(("итоги", "по машине", vid))
        if (Q(g["left"]["mass_kg"]), Q(g["left"]["time_min"])) != (mc - m, tc - t):
            errs.append(("итоги", "остаток", vid))
        um, ut = ref["used"][vid]
        if (Q(g["overflow"]["mass_kg"]), Q(g["overflow"]["time_min"])) != (max(0, um - mc), max(0, ut - tc)):
            errs.append(("превышение", "величина", vid))
        if g["additions_blocked"] != (vid in ref["blocked"]):
            errs.append(("превышение", "флаг блокировки", vid))
        # 3. нарушения лимитов
        if (m > mc or t > tc) and not (vid in ref["blocked"] and set(g["selected"]) == set(d.served.get(vid, []))):
            errs.append(("нарушение", "лимит", f"{vid}: {m}/{t} при {mc}/{tc}"))
        # 4. блокированной машине ничего не добавлено
        if vid in ref["blocked"] and g["added"]:
            errs.append(("нарушение", "добавлено заблокированной", vid))
        # 5. выполненные не потеряны и не перенесены
        if not set(d.served.get(vid, [])) <= set(g["selected"]):
            errs.append(("нарушение", "потерян выполненный", vid))
    # 6. повторные назначения и неизвестные точки
    c = Counter(i for g in res["vehicles"] for i in g["selected"])
    if any(x > 1 for x in c.values()):
        errs.append(("нарушение", "повтор", str([i for i, x in c.items() if x > 1])))
    if set(c) - set(P):
        errs.append(("нарушение", "неизвестная точка", str(set(c) - set(P))))
    # 7. причины отложения
    gotr = {x["id"]: x["blocked_by"] for x in res["deferred"]}
    if gotr != ref["reasons"]:
        errs.append(("объяснение", "причины отложения", f"получили {gotr}, эталон {ref['reasons']}"))
    if ref["tie"]:
        errs.append(("_ничья", ref["tie"] + (" + выполненные" if any(d.served.values()) else ""), ""))
    return errs


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    impl_path = sys.argv[sys.argv.index("--impl") + 1] if "--impl" in sys.argv else paths.ROOT / "core" / "optimizer.py"
    if "--impl" in sys.argv:
        args = [a for a in args if a != str(impl_path)]
    impl = load_impl(impl_path)
    rng = random.Random(seed)
    stats, fails, crashes = Counter(), [], 0
    shape = Counter()
    t0 = time.time()
    for k in range(n):
        try:
            d, cat = scenario(rng, impl)
            errs = compare(d, impl)
        except Exception as e:                       # падение реализации — тоже ошибка
            crashes += 1
            if len(fails) < 20:
                fails.append({"n": k, "crash": repr(e)})
            continue
        stats[cat] += 1
        shape[f"{len(d.raw_vehicles)} маш."] += 1
        for e in errs:
            if e[0] == "_ничья":
                stats[f"ничья решалась {e[1]}"] += 1
        errs = [e for e in errs if e[0] != "_ничья"]
        for e in errs:
            stats[f"ОШИБКА {e[0]}: {e[1]}"] += 1
        if errs and len(fails) < 20:
            fails.append({"n": k, "category": cat, "errors": errs,
                          "state": {"vehicles": d.raw_vehicles, "points": d.raw_points, "served": d.served,
                                    "urgent_threshold_pct": d.threshold}})
    bad = sum(1 for f in fails) and len({f["n"] for f in fails})
    total_err = sum(v for k, v in stats.items() if k.startswith("ОШИБКА"))
    print(f"Смен: {n} (seed {seed}), реализация: {Path(impl_path).name}, {time.time() - t0:.1f} с")
    print("  " + ", ".join(f"{k}: {v}" for k, v in sorted(shape.items())))
    for k in ("без выполненных", "выполненные в пределах", "превышение лимита"):
        print(f"  {k}: {stats[k]}")
    for k in sorted(x for x in stats if x.startswith("ничья")):
        print(f"  {k}: {stats[k]}")
    print(f"  падений: {crashes}")
    errs = {k: v for k, v in stats.items() if k.startswith("ОШИБКА")}
    for k, v in sorted(errs.items()):
        print(f"  {k}: {v}")
    if fails:
        out = paths.ROOT / "results" / "stress_failures.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(fails, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(f"  примеры расхождений: {out}")
    ok = not errs and not crashes
    print("ИТОГ:", "✅ расхождений нет" if ok else "❌ есть расхождения")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

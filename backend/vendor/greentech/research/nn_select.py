"""Гипотеза 1: нейросеть выбирает точки, скрипт следит за лимитами. Сравнение с точным оптимумом.

  · Сеть (MLP) обучается на точных решениях: для каждой точки — «входит ли она в оптимальный план».
    Признаки точки: срочность, заполнение, масса и время относительно лимитов парка и самой большой
    машины, «плотность» (масса / время), ранги внутри смены и общая загруженность смены.
  · Декодер (скрипт): точки по убыванию оценки сети; каждая кладётся в машину, где она помещается
    и остаётся меньше всего запаса (best fit); не помещается никуда — пропускается.
    Поэтому план ВСЕГДА выполним — нарушения лимитов исключены построением (и проверяются reference.verify).
  · Эвристика без обучения: тот же декодер, порядок «срочные вперёд, тяжёлые вперёд».
  · Режим A из кейса: по порядку ID, первой подходящей машине.

Обучение и проверка — на разных сменах. Отдельно: сеть, обученная только на малых сменах.
  python nn_select.py [обучающих_смен=2500]   → results/nn_select.md
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import random
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

import reference
from optimizer import optimize_fleet, parse_points, greedy_baseline

ROOT = Path(__file__).resolve().parents[1]


def gen_shift(rng, n, k):
    pts = [{"id": f"P{i:02d}", "fill_pct": rng.choice([40, 55, 70, 80, 85, 88, 92, 97]),
            "mass_kg": rng.randint(5, 40), "time_min": rng.randint(5, 30)} for i in range(1, n + 1)]
    veh = [{"id": f"V{j + 1}", "mass_kg": rng.randint(30, 100), "time_min": rng.randint(25, 80)} for j in range(k)]
    return {"urgent_threshold_pct": 85, "vehicles": veh, "points": pts, "served": {}}


def features(state):
    P = state["points"]; V = state["vehicles"]
    M = sum(v["mass_kg"] for v in V); T = sum(v["time_min"] for v in V)
    mM = max(v["mass_kg"] for v in V); mT = max(v["time_min"] for v in V)
    mass = np.array([p["mass_kg"] for p in P], float); tim = np.array([p["time_min"] for p in P], float)
    urg = np.array([p["fill_pct"] >= state["urgent_threshold_pct"] for p in P], float)
    fill = np.array([p["fill_pct"] for p in P], float) / 100
    rank = lambda x: x.argsort().argsort() / max(1, len(x) - 1)
    dens = mass / tim
    load_m = mass.sum() / M; load_t = tim.sum() / T
    urg_load_m = (mass * urg).sum() / M; urg_load_t = (tim * urg).sum() / T
    return np.column_stack([
        urg, fill, mass / M, tim / T, mass / mM, tim / mT, dens / dens.mean(),
        rank(mass), rank(tim), rank(dens), np.full(len(P), load_m), np.full(len(P), load_t),
        np.full(len(P), urg_load_m), np.full(len(P), urg_load_t), np.full(len(P), len(V)),
        np.full(len(P), urg.mean()), np.full(len(P), len(P) / 16)])


def exact(state):
    pts = parse_points(state["points"]); caps = [(Fraction(v["mass_kg"]), Fraction(v["time_min"])) for v in state["vehicles"]]
    a = optimize_fleet(pts, caps)
    return {v["id"]: sorted(i for i, k in a.items() if k == n) for n, v in enumerate(state["vehicles"])}


def decode(state, order):
    rem = {v["id"]: [v["mass_kg"], v["time_min"]] for v in state["vehicles"]}
    plan = {v: [] for v in rem}
    P = state["points"]
    for i in order:
        p = P[i]
        fit = [(min((r[0] - p["mass_kg"]) / v["mass_kg"], (r[1] - p["time_min"]) / v["time_min"]), vid)
               for vid, r, v in ((vid, rem[vid], next(x for x in state["vehicles"] if x["id"] == vid)) for vid in rem)
               if r[0] >= p["mass_kg"] and r[1] >= p["time_min"]]
        if fit:
            _, vid = min(fit)
            rem[vid][0] -= p["mass_kg"]; rem[vid][1] -= p["time_min"]; plan[vid].append(p["id"])
    return {v: sorted(x) for v, x in plan.items()}


def heuristic_order(state):
    P = state["points"]
    return sorted(range(len(P)), key=lambda i: (P[i]["fill_pct"] < 85, -P[i]["mass_kg"], P[i]["time_min"]))


def modeA(state):
    pts = parse_points(state["points"]); caps = [(Fraction(v["mass_kg"]), Fraction(v["time_min"])) for v in state["vehicles"]]
    a = greedy_baseline(pts, caps)
    return {v["id"]: sorted(i for i, k in a.items() if k == n) for n, v in enumerate(state["vehicles"])}


def dataset(rng, count, sizes, ks):
    X, y, shifts = [], [], []
    for _ in range(count):
        st = gen_shift(rng, rng.choice(sizes), rng.choice(ks))
        plan = exact(st)
        chosen = {i for ids in plan.values() for i in ids}
        X.append(features(st)); y += [p["id"] in chosen for p in st["points"]]
        shifts.append((st, plan))
    return np.vstack(X), np.array(y), shifts


def evaluate(shifts, methods):
    out = {}
    for name, fn in methods.items():
        opt = lost = viol = lost_shifts = 0; mass_gap = []; secs = 0.0
        for st, ref_plan in shifts:
            t0 = time.perf_counter(); plan = fn(st); secs += time.perf_counter() - t0
            g = reference.metrics(st, plan); r = reference.metrics(st, ref_plan)
            viol += len(reference.verify(st, plan))
            opt += g == r
            lost += r[0] - g[0]; lost_shifts += r[0] > g[0]
            mass_gap.append(float((r[1] - g[1]) / r[1]) if r[1] else 0.0)
        n = len(shifts)
        out[name] = {"optimal": opt / n, "lost_urgent": lost, "lost_per_100": 100 * lost / n,
                     "shifts_losing": lost_shifts / n, "mass_gap": float(np.mean(mass_gap)),
                     "violations": viol, "ms": 1000 * secs / n}
    return out


def main():
    n_train = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
    rng = random.Random(42)
    t0 = time.time()
    Xall, yall, _ = dataset(rng, n_train, [6, 7, 8, 10, 12, 14, 16], [2, 3])
    Xs, ys, _ = dataset(rng, n_train, [6, 7, 8], [2, 3])
    print(f"обучающие данные: {time.time() - t0:.0f} с", flush=True)
    nets = {}
    for name, (X, y) in {"все размеры": (Xall, yall), "только малые": (Xs, ys)}.items():
        sc = StandardScaler().fit(X)
        net = MLPClassifier(hidden_layer_sizes=(64, 64), max_iter=400, early_stopping=True, random_state=0).fit(sc.transform(X), y)
        nets[name] = (sc, net)
        print(f"сеть «{name}»: точность классификации точек на валидации {net.best_validation_score_:.3f}", flush=True)

    def nn(name):
        sc, net = nets[name]
        return lambda st: decode(st, list(np.argsort(-net.predict_proba(sc.transform(features(st)))[:, 1])))

    methods = {"Точный оптимизатор": exact, "Нейросеть (все размеры) + проверка": nn("все размеры"),
               "Нейросеть (только малые) + проверка": nn("только малые"),
               "Эвристика «срочные и тяжёлые вперёд» + проверка": lambda st: decode(st, heuristic_order(st)),
               "Режим A (по порядку ID)": modeA}
    test_rng = random.Random(777)
    groups = {"Малые: 6–8 точек, 2–3 машины": ([6, 7, 8], 600), "Большие: 14–16 точек, 2–3 машины": ([14, 15, 16], 300)}
    res = {}
    for g, (sizes, cnt) in groups.items():
        _, _, shifts = dataset(test_rng, cnt, sizes, [2, 3])
        res[g] = (cnt, evaluate(shifts, methods))
        print(g, "готово", flush=True)

    L = ["# Гипотеза: нейросеть выбирает точки, скрипт проверяет выполнимость", "",
         f"Обучение: {n_train} смен (6–16 точек) и отдельно {n_train} малых смен; разметка — точный оптимизатор. "
         "Проверка — на новых сменах. «Оптимален» — совпадает с точным планом по срочным, массе и времени.", ""]
    for g, (cnt, r) in res.items():
        L += [f"## {g} ({cnt} смен)", "",
              "| Метод | Оптимальных планов | Потеряно срочных на 100 смен | Смен с потерей срочной | Недобор массы | Нарушений лимитов | мс на смену |",
              "|---|---|---|---|---|---|---|"]
        for m, x in r.items():
            L.append(f"| {m} | {100 * x['optimal']:.1f}% | {x['lost_per_100']:.1f} | {100 * x['shifts_losing']:.1f}% | "
                     f"{100 * x['mass_gap']:.1f}% | {x['violations']} | {x['ms']:.2f} |")
        L.append("")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "nn_select.md").write_text("\n".join(L), encoding="utf-8")
    json.dump({g: r for g, (c, r) in res.items()}, open(ROOT / "results" / "nn_select.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()

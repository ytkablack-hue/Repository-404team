"""Монте-Карло: насколько надёжны планы, если время заездов и масса партий неточны.

Для смены перебираются ВСЕ допустимые по плановым значениям назначения точек
(«пропустить / машина 1..N»). На одних и тех же случайных сценариях (общие случайные числа —
честное сравнение планов) для каждого считается вероятность, что ВСЕ машины уложатся
в оба лимита. Выполненные заезды считаются известными точно (они уже случились).

Надёжный выбор (вероятностное ограничение): лучший по правилам кейса план среди тех,
у кого P(уложиться) ≥ цели. Выбор делается на одном наборе сценариев, а вероятность
сообщается по другому, независимому, иначе оценка завышается из-за отбора.

  python monte_carlo.py   → results/monte_carlo.md, results/monte_carlo.json
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import itertools
import json
import math
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.stats import norm

from optimizer import Dispatcher, load_json, parse_points, parse_vehicles

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"


# ---------------------------------------------------------------- сценарии

def draw(cfg, n_points, n, rng, common_share=None):
    """Множители фактического времени и массы: массивы n × n_points."""
    share = cfg["traffic_common_share"] if common_share is None else common_share
    s2 = math.log(1 + cfg["time_cv"] ** 2)
    s = math.sqrt(s2)
    z = math.sqrt(1 - share) * rng.standard_normal((n, n_points)) + math.sqrt(share) * rng.standard_normal((n, 1))
    tm = np.exp(-s2 / 2 + s * z)                       # среднее 1, коэф. вариации time_cv
    e = cfg["mass_rel_error"]
    mm = rng.uniform(1 - e, 1 + e, (n, n_points))
    return tm, mm


# ---------------------------------------------------------------- планы

def enumerate_plans(state):
    pts = parse_points(state["points"], state.get("urgent_threshold_pct", 85))
    veh = parse_vehicles(state["vehicles"])
    served = state.get("served", {})
    by = {p.id: p for p in pts}
    fixed = {i for x in served.values() for i in x}
    free = sorted((p for p in pts if p.id not in fixed), key=lambda p: p.id)
    used = [(sum((by[i].mass for i in served.get(v.id, [])), Fraction(0)),
             sum((by[i].time for i in served.get(v.id, [])), Fraction(0))) for v in veh]
    if any(um > v.mass_cap or ut > v.time_cap for v, (um, ut) in zip(veh, used)):
        raise ValueError("в смене есть машина с уже превышенным лимитом — анализ не применим")
    plans = []
    for combo in itertools.product([-1] + list(range(len(veh))), repeat=len(free)):
        ok = True
        load = [list(u) for u in used]
        for p, k in zip(free, combo):
            if k >= 0:
                load[k][0] += p.mass; load[k][1] += p.time
                if load[k][0] > veh[k].mass_cap or load[k][1] > veh[k].time_cap:
                    ok = False; break
        if not ok:
            continue
        sel = [p for p, k in zip(free, combo) if k >= 0]
        allids = sorted([p.id for p in sel] + list(fixed))
        owner = {**{p.id: k for p, k in zip(free, combo) if k >= 0},
                 **{i: n for n, v in enumerate(veh) for i in served.get(v.id, [])}}
        u = sum(p.urgent for p in sel) + sum(by[i].urgent for i in fixed)
        m = sum((p.mass for p in sel), Fraction(0)) + sum((by[i].mass for i in fixed), Fraction(0))
        t = sum((p.time for p in sel), Fraction(0)) + sum((by[i].time for i in fixed), Fraction(0))
        plans.append({"combo": combo, "key": (-u, -m, t, allids, [owner[i] for i in allids]),
                      "urgent": u, "mass": m, "time": t,
                      "text": "; ".join(f"{v.id}: " + ("+".join(sorted(served.get(v.id, []) +
                                        [p.id for p, k in zip(free, combo) if k == n])) or "—")
                                        for n, v in enumerate(veh))})
    plans.sort(key=lambda x: x["key"])
    return plans, free, veh, used


def reliability(plans, free, veh, used, tm, mm, chunk=2000):
    """P(все машины в лимитах) для каждого плана + P по каждой машине и причине."""
    t = np.array([float(p.time) for p in free]); m = np.array([float(p.mass) for p in free])
    AT, AM = tm * t, mm * m                            # фактические время и масса (сценарии × точки)
    C = np.array([p["combo"] for p in plans]).reshape(len(plans), len(free))
    res = {"all": np.zeros(len(plans)), "veh": np.zeros((len(plans), len(veh), 2))}
    for a in range(0, len(plans), chunk):
        Cc = C[a:a + chunk]
        ok = np.ones((tm.shape[0], len(Cc)), bool)
        for k, v in enumerate(veh):
            I = (Cc == k).astype(float)                # план × точка
            okm = AM @ I.T + float(used[k][0]) <= float(v.mass_cap)
            okt = AT @ I.T + float(used[k][1]) <= float(v.time_cap)
            res["veh"][a:a + chunk, k, 0] = okm.mean(0)
            res["veh"][a:a + chunk, k, 1] = okt.mean(0)
            ok &= okm & okt
        res["all"][a:a + chunk] = ok.mean(0)
    return res


def ci(p, n):
    h = 1.96 * math.sqrt(max(p * (1 - p), 1e-12) / n)
    return max(0, p - h), min(1, p + h)


# ---------------------------------------------------------------- проверка генератора

def self_test(cfg):
    """Случай с точным ответом: одна точка 30 кг / 15 мин, лимиты 30 кг / 20 мин.
    P(масса ≤ 30) = P(U ≤ 1) = 0.5 ровно; P(время ≤ 20) = Φ((ln(4/3) + σ²/2) / σ)."""
    rng = np.random.default_rng(1)
    n = 200_000
    tm, mm = draw(cfg, 1, n, rng)
    s2 = math.log(1 + cfg["time_cv"] ** 2)
    exact_t = norm.cdf((math.log(20 / 15) + s2 / 2) / math.sqrt(s2))
    est_m = float((30 * mm[:, 0] <= 30).mean())
    est_t = float((15 * tm[:, 0] <= 20).mean())
    mean_t, cv_t = float(tm.mean()), float(tm.std() / tm.mean())
    return {"P(масса)": (est_m, 0.5), "P(время)": (est_t, exact_t),
            "среднее множителя времени": (mean_t, 1.0), "разброс времени": (cv_t, cfg["time_cv"])}


# ---------------------------------------------------------------- анализ смены

def analyse(name, state, cfg):
    t0 = time.perf_counter()
    plans, free, veh, used = enumerate_plans(state)
    rng = np.random.default_rng(cfg["seed"])
    tm_s, mm_s = draw(cfg, len(free), cfg["scenarios_select"], rng)
    tm_c, mm_c = draw(cfg, len(free), cfg["scenarios_check"], rng)
    sel = reliability(plans, free, veh, used, tm_s, mm_s)
    chk = reliability(plans, free, veh, used, tm_c, mm_c)
    tm_r, mm_r = draw(cfg, len(free), cfg["scenarios_check"], np.random.default_rng(cfg["seed"] + 1),
                      common_share=cfg["sensitivity_common_share"])
    corr = reliability(plans, free, veh, used, tm_r, mm_r)

    d = Dispatcher.from_shift(json.loads(json.dumps(state)))
    opt_text = "; ".join(f"{v['id']}: {'+'.join(v['selected']) or '—'}" for v in d.result["vehicles"])
    assert plans[0]["text"] == opt_text, (plans[0]["text"], opt_text)   # перебор согласован с оптимизатором

    nC = cfg["scenarios_check"]

    def row(i):
        p = plans[i]
        return {"plan": p["text"], "urgent": p["urgent"], "mass": float(p["mass"]), "time": float(p["time"]),
                "P": float(chk["all"][i]), "CI": ci(float(chk["all"][i]), nC), "P_corr": float(corr["all"][i]),
                "veh": {v.id: {"mass": float(chk["veh"][i, k, 0]), "time": float(chk["veh"][i, k, 1])}
                        for k, v in enumerate(veh)}}

    targets = []
    for tgt in cfg["targets"]:
        idx = next((i for i in range(len(plans)) if sel["all"][i] >= tgt), None)
        targets.append({"target": tgt, **(row(idx) if idx is not None else {"plan": None}),
                        "P_select": float(sel["all"][idx]) if idx is not None else None})
    # сколько планов с максимумом срочных и какова их лучшая надёжность
    umax = plans[0]["urgent"]
    best_same_urgent = max((i for i in range(len(plans)) if plans[i]["urgent"] == umax), key=lambda i: sel["all"][i])
    return {"name": name, "n_plans": len(plans), "n_free": len(free),
            "vehicles": [{"id": v.id, "mass": float(v.mass_cap), "time": float(v.time_cap),
                          "used": [float(x) for x in u]} for v, u in zip(veh, used)],
            "optimal": row(0), "top": [row(i) for i in range(min(8, len(plans)))],
            "best_same_urgent": row(best_same_urgent), "targets": targets,
            "sec": round(time.perf_counter() - t0, 2)}


def pct(x):
    return f"{100 * x:.1f}%"


def main():
    cfg = load_json(ROOT / "data" / "uncertainty.json")
    OUT.mkdir(exist_ok=True)
    states = []
    base = load_json(ROOT / "data" / "shift_fleet.json")
    states.append(("Контрольная смена (2 машины)", {**base, "served": {}}))
    states.append(("Поломка: A выполнен, V2 → 25 мин", load_json(ROOT / "data" / "shift_breakdown.json")))
    exp = load_json(ROOT / "data" / "experiment_shifts.json")
    for sh in exp["shifts"]:
        states.append((f"{sh['id']} {sh['title']}", {"urgent_threshold_pct": exp["urgent_threshold_pct"],
                                                     "vehicles": sh["vehicles"], "points": sh["points"], "served": {}}))
    st = self_test(cfg)
    res = [analyse(n, s, cfg) for n, s in states]

    L = ["# Монте-Карло: надёжность планов при неточном времени и массе", "",
         f"Модель: время заезда = план × логнормальный множитель (среднее 1, разброс {pct(cfg['time_cv'])}); "
         f"масса = оценка × U(1 ± {cfg['mass_rel_error']:.0%}); заезды независимы. "
         f"Выполненные заезды известны точно. Сценариев: {cfg['scenarios_select']:,} для выбора + "
         f"{cfg['scenarios_check']:,} независимых для оценки (± — 95% доверительный интервал).", "",
         "**Проверка генератора на случае с точным ответом** (точка 30 кг/15 мин, лимиты 30 кг/20 мин, 200 000 сценариев):", "",
         "| Величина | Монте-Карло | Точно |", "|---|---|---|"]
    for k, (a, b) in st.items():
        L.append(f"| {k} | {a:.4f} | {b:.4f} |")
    L += ["", "## Насколько надёжен оптимальный по правилам план", "",
          "| Смена | Допустимых планов | Оптимальный план | Срочных / кг | P(уложиться) | При общих пробках | Слабое место |",
          "|---|---|---|---|---|---|---|"]
    for r in res:
        o = r["optimal"]
        weak = min(((v, lim, p) for v, x in o["veh"].items() for lim, p in x.items()), key=lambda z: z[2])
        L.append(f"| {r['name']} | {r['n_plans']} | {o['plan']} | {o['urgent']} / {o['mass']:g} | "
                 f"**{pct(o['P'])}** (±{100 * (o['CI'][1] - o['P']):.1f}) | {pct(o['P_corr'])} | "
                 f"{weak[0]}, {'масса' if weak[1] == 'mass' else 'время'}: {pct(weak[2])} |")
    L += ["", "## Цена надёжности: лучший по правилам план с P ≥ цели", "",
          "Выбор — по первому набору сценариев, P — по второму, независимому.", ""]
    for r in res:
        L += [f"### {r['name']}", "", "| Цель | План | Срочных | кг | мин | P (проверка) | P при общих пробках |",
              "|---|---|---|---|---|---|---|",
              f"| оптимум | {r['optimal']['plan']} | {r['optimal']['urgent']} | {r['optimal']['mass']:g} | "
              f"{r['optimal']['time']:g} | {pct(r['optimal']['P'])} | {pct(r['optimal']['P_corr'])} |"]
        for t in r["targets"]:
            if t["plan"] is None:
                L.append(f"| ≥ {pct(t['target'])} | нет такого плана | | | | | |")
            else:
                L.append(f"| ≥ {pct(t['target'])} | {t['plan']} | {t['urgent']} | {t['mass']:g} | {t['time']:g} | "
                         f"{pct(t['P'])} | {pct(t['P_corr'])} |")
        b = r["best_same_urgent"]
        L += ["", f"Самый надёжный план с тем же числом срочных ({b['urgent']}): {b['plan']} — "
                  f"{b['mass']:g} кг, P = {pct(b['P'])}.", ""]
    L += [f"«При общих пробках» — та же модель, но {pct(cfg['sensitivity_common_share'])} разброса времени общие "
          f"для всех заездов дня (одна пробка задерживает всех)."]
    (OUT / "monte_carlo.md").write_text("\n".join(L), encoding="utf-8")
    json.dump({"config": cfg, "self_test": st, "shifts": res}, open(OUT / "monte_carlo.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("\n".join(L))


if __name__ == "__main__":
    main()

"""Сравнительный эксперимент GreenTech: режимы A, B, C против независимого эталона.

  A — точки по порядку ID; каждая уходит первой машине (по номеру), которой хватает обоих остатков.
  B — последовательно: сначала лучший рейс последней машины (для двух машин — V2) по правилам кейса,
      затем лучший рейс предыдущей по оставшимся точкам, и так до V1.
  C — совместная оптимизация всех машин (optimizer.optimize_fleet).

Для каждой смены из data/experiment_shifts.json три прогона:
  R1 исходный; R2 лимит времени V2 снижен на 5 мин;
  R3 первый заезд плана C (из R1) выполнен и зафиксирован + то же снижение.
Всем режимам передаётся одно и то же состояние. Эталон — reference.py (без общего кода с optimizer.py).

Запуск:  python experiment.py      → results/results.jsonl, results/results.csv,
                                     results/reference/*.json, results/report.md
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import csv
import json
import time
from fractions import Fraction
from pathlib import Path

import reference
from optimizer import parse_points, parse_vehicles, optimize_fleet, greedy_baseline, load_json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
MODES = ("A", "B", "C")
ZERO = Fraction(0)


# ---------------------------------------------------------------- режимы (core/modes.py)

from modes import _prepare, mode_A, mode_B, mode_C, RUNNERS  # noqa: E402


# ---------------------------------------------------------------- сценарии

def build_scenarios(cfg):
    proto = cfg["protocol"]
    thr = cfg.get("urgent_threshold_pct", 85)
    out = []
    for sh in cfg["shifts"]:
        base = {"urgent_threshold_pct": thr, "vehicles": sh["vehicles"], "points": sh["points"], "served": {}}
        reduced = [dict(v, time_min=v["time_min"] - proto["reduce_time_min"]) if v["id"] == proto["reduce_vehicle"] else dict(v)
                   for v in sh["vehicles"]]
        r1 = base
        r2 = dict(base, vehicles=reduced)
        planC = mode_C(r1)
        first = min(i for ids in planC.values() for i in ids)
        owner = next(v for v, ids in planC.items() if first in ids)
        r3 = dict(base, vehicles=reduced, served={owner: [first]})
        lim = lambda vs: ", ".join(f"{v['id']} {v['mass_kg']} кг/{v['time_min']} мин" for v in vs)
        out += [
            {"scenario": f"{sh['id']}-R1", "shift": sh, "run": "исходный", "state": r1, "input": lim(sh["vehicles"])},
            {"scenario": f"{sh['id']}-R2", "shift": sh, "run": f"{proto['reduce_vehicle']} −{proto['reduce_time_min']} мин",
             "state": r2, "input": lim(reduced)},
            {"scenario": f"{sh['id']}-R3", "shift": sh,
             "run": f"заезд {first} ({owner}) выполнен + {proto['reduce_vehicle']} −{proto['reduce_time_min']} мин",
             "state": r3, "input": lim(reduced) + f"; выполнено {owner}: {first}"},
        ]
    return out


def build_controls(cfg):
    out = []
    for c in cfg.get("controls", []):
        pts = load_json(ROOT / "data" / c["points_from"])["points"]
        st = {"urgent_threshold_pct": cfg.get("urgent_threshold_pct", 85), "vehicles": c["vehicles"],
              "points": pts, "served": c["served"]}
        lim = ", ".join(f"{v['id']} {v['mass_kg']} кг/{v['time_min']} мин" for v in c["vehicles"])
        if c["served"]:
            lim += "; выполнено " + ", ".join(f"{v}: {'+'.join(p)}" for v, p in c["served"].items())
        out.append({"scenario": c["id"], "shift": c, "run": c["title"], "state": st, "input": lim, "expect": c["expect"]})
    return out


# ---------------------------------------------------------------- прогон

def _n(x):
    return int(x) if x.denominator == 1 else float(x)


def ms(m):
    return {"urgent": m[0], "mass_kg": _n(m[1]), "time_min": _n(m[2])}


def plan_str(plan):
    return "; ".join(f"{v}: {'+'.join(ids) or '—'}" for v, ids in plan.items())


def run_all(scenarios, write_refs=True):
    rows = []
    for sc in scenarios:
        t0 = time.perf_counter()
        ref = reference.solve(sc["state"])
        ref_ms = (time.perf_counter() - t0) * 1000
        if write_refs:
            (OUT / "reference").mkdir(parents=True, exist_ok=True)
            json.dump({"scenario": sc["scenario"], "input": sc["state"], "metrics": ms(ref["metrics"]),
                       "plan": ref["plan"], "optimal_plans": ref["optimal_plans"], "checked_plans": ref["checked"],
                       "time_ms": round(ref_ms, 2)},
                      open(OUT / "reference" / f"{sc['scenario']}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        for mode in MODES:
            t0 = time.perf_counter()
            plan = RUNNERS[mode](sc["state"])
            dt = (time.perf_counter() - t0) * 1000
            got = reference.metrics(sc["state"], plan)
            viol = reference.verify(sc["state"], plan)
            rows.append({
                "scenario": sc["scenario"], "shift_title": sc["shift"]["title"], "run": sc["run"],
                "input": sc["input"], "mode": mode,
                "expected": ms(ref["metrics"]), "expected_plan": plan_str(ref["plan"]),
                "actual": ms(got), "actual_plan": plan_str(plan),
                "optimal": got == ref["metrics"],
                "loss": {"urgent": ref["metrics"][0] - got[0], "mass_kg": _n(ref["metrics"][1] - got[1]),
                         "time_min": _n(got[2] - ref["metrics"][2])},
                "violations": viol, "time_ms": round(dt, 3), "_plan": plan, "_ref": ref,
            })
    return rows


# ---------------------------------------------------------------- разбор проигрыша B

def explain_B_loss(sc, rows):
    st = sc["state"]
    by = {r["mode"]: r for r in rows if r["scenario"] == sc["scenario"]}
    b, c = by["B"]["_plan"], by["C"]["_plan"]
    thr = Fraction(str(st.get("urgent_threshold_pct", 85)))
    P = {p["id"]: p for p in st["points"]}
    urgent = lambda i: Fraction(str(P[i]["fill_pct"])) >= thr
    inB = {i for ids in b.values() for i in ids}
    lost = sorted(i for ids in c.values() for i in ids if urgent(i) and i not in inB)
    vids = [v["id"] for v in st["vehicles"]]
    cap = {v["id"]: v for v in st["vehicles"]}
    load = lambda ids: (sum(P[i]["mass_kg"] for i in ids), sum(P[i]["time_min"] for i in ids))
    last, first = vids[-1], vids[0]
    lines = []
    bl, cl = load(b[last]), load(c[last])
    lines.append(f"Режим B: {last} первой берёт свой лучший одиночный рейс {'+'.join(b[last])} "
                 f"({sum(urgent(i) for i in b[last])} срочн., {bl[0]} кг, {bl[1]} мин). "
                 f"В совместном плане C у {last} другой рейс: {'+'.join(c[last])} "
                 f"({sum(urgent(i) for i in c[last])} срочн., {cl[0]} кг, {cl[1]} мин).")
    for p in lost:
        why = []
        for v in vids:
            m, t = load(b[v])
            r = []
            if m + P[p]["mass_kg"] > cap[v]["mass_kg"]:
                r.append(f"масса {m}+{P[p]['mass_kg']}>{cap[v]['mass_kg']} кг")
            if t + P[p]["time_min"] > cap[v]["time_min"]:
                r.append(f"время {t}+{P[p]['time_min']}>{cap[v]['time_min']} мин")
            why.append(f"{v} ({'+'.join(b[v]) or 'пусто'}): " + ", ".join(r))
        owner = next(v for v in vids if p in c[v])
        lines.append(f"Потерянная срочная точка **{p}** ({P[p]['fill_pct']}%, {P[p]['mass_kg']} кг, {P[p]['time_min']} мин). "
                     f"В C её везёт {owner}. В B она не помещается никуда: " + "; ".join(why) + ".")
    lines.append(f"Итог B: {by['B']['actual']['urgent']} срочн., {by['B']['actual']['mass_kg']} кг; "
                 f"итог C (= эталон): {by['C']['actual']['urgent']} срочн., {by['C']['actual']['mass_kg']} кг.")
    return lost, lines


# ---------------------------------------------------------------- отчёт

def fmt(m):
    return f"{m['urgent']} срочн. / {m['mass_kg']} кг / {m['time_min']} мин"


def main():
    cfg = load_json(ROOT / "data" / "experiment_shifts.json")
    OUT.mkdir(exist_ok=True)
    scenarios = build_scenarios(cfg)
    rows = run_all(scenarios)
    controls = build_controls(cfg)
    crow = run_all(controls, write_refs=False)

    public = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    with open(OUT / "results.jsonl", "w", encoding="utf-8") as f:
        for r in public:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(OUT / "results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "mode", "expected", "actual", "actual_plan", "optimal",
                    "loss_urgent", "loss_mass_kg", "extra_time_min", "violations", "time_ms"])
        for r in public:
            w.writerow([r["scenario"], r["mode"], fmt(r["expected"]), fmt(r["actual"]), r["actual_plan"],
                        r["optimal"], r["loss"]["urgent"], r["loss"]["mass_kg"], r["loss"]["time_min"],
                        len(r["violations"]), r["time_ms"]])

    n = len(scenarios)
    summary = {m: {"optimal": sum(r["optimal"] for r in rows if r["mode"] == m),
                   "violations": sum(len(r["violations"]) for r in rows if r["mode"] == m),
                   "lost_urgent": sum(r["loss"]["urgent"] for r in rows if r["mode"] == m),
                   "lost_on_urgent": sum(r["loss"]["urgent"] > 0 for r in rows if r["mode"] == m),
                   "lost_on_mass": sum(r["loss"]["urgent"] == 0 and r["loss"]["mass_kg"] > 0 for r in rows if r["mode"] == m),
                   "lost_on_time": sum(r["loss"]["urgent"] == 0 and r["loss"]["mass_kg"] == 0 and r["loss"]["time_min"] > 0
                                       for r in rows if r["mode"] == m),
                   "time_ms": round(sum(r["time_ms"] for r in rows if r["mode"] == m), 2)} for m in MODES}

    L = ["# Сравнительный эксперимент GreenTech: режимы A, B, C", "",
         "Режимы: **A** — по порядку ID, точку получает первая машина, которой хватает обоих лимитов; "
         "**B** — сначала лучший рейс V2, затем V1 по оставшимся точкам; **C** — совместная оптимизация.",
         "Эталон — `reference.py`: полный перебор «пропустить / V1 / V2» для каждой свободной точки, общего кода с оптимизатором нет. "
         "Режим считается оптимальным, если совпадает с эталоном по срочным точкам, массе и времени (в этом порядке).", "",
         "## Итог по 12 сменам-прогонам", "",
         "| Режим | Оптимален | Нарушений лимитов / повторов | Проиграл по срочности | …по массе (срочных столько же) | …по времени | Потеряно срочных точек (сумма) | Время, мс (всего) |",
         "|---|---|---|---|---|---|---|---|"]
    for m in MODES:
        s = summary[m]
        L.append(f"| {m} | **{s['optimal']} из {n}** | {s['violations']} | {s['lost_on_urgent']} | {s['lost_on_mass']} | "
                 f"{s['lost_on_time']} | {s['lost_urgent']} | {s['time_ms']} |")
    L += ["", "## Смены", ""]
    for sh in cfg["shifts"]:
        L.append(f"**{sh['id']} — {sh['title']}.** {sh['note']}. Машины: "
                 + ", ".join(f"{v['id']} {v['mass_kg']} кг/{v['time_min']} мин" for v in sh["vehicles"]) + ". Точки: "
                 + ", ".join(f"{p['id']} {p['fill_pct']}%/{p['mass_kg']} кг/{p['time_min']} мин" for p in sh["points"]) + ".")
        L.append("")
    L += ["## Все прогоны", "",
          "| Сценарий | Прогон | Эталон | Режим | План режима | Итог режима | Оптимален | Нарушения | мс |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in public:
        L.append(f"| {r['scenario']} | {r['run']} | {fmt(r['expected'])} | {r['mode']} | {r['actual_plan']} | "
                 f"{fmt(r['actual'])} | {'✅' if r['optimal'] else '❌'} | {len(r['violations'])} | {r['time_ms']} |")

    L += ["", "## Где раздельный выбор (B) теряет срочную точку", ""]
    b_losses = [sc for sc in scenarios
                if next(r for r in rows if r["scenario"] == sc["scenario"] and r["mode"] == "B")["loss"]["urgent"] > 0]
    if not b_losses:
        L.append("В этом наборе B не потерял ни одной срочной точки.")
    for sc in b_losses:
        lost, lines = explain_B_loss(sc, rows)
        L.append(f"### {sc['scenario']} ({sc['shift']['title']}, {sc['run']})")
        L += ["- " + x for x in lines]
        L.append("")

    L += ["## Контрольные сравнения с предыдущих страниц кейса", "",
          "| Сценарий | Вход | Ожидание из кейса | Режим | План | Итог | Оптимален |", "|---|---|---|---|---|---|---|"]
    for r, sc in zip(crow, [c for c in controls for _ in MODES]):
        L.append(f"| {r['scenario']} | {r['input']} | {sc['expect']} | {r['mode']} | {r['actual_plan']} | {fmt(r['actual'])} | "
                 f"{'✅' if r['optimal'] else '❌'} |")
    L += ["", "## Повторный запуск", "", "    python experiment.py", "",
          "Входы: `data/experiment_shifts.json`. Эталоны: `results/reference/*.json`. "
          "Результаты: `results/results.jsonl` и `results/results.csv` (одна строка = сценарий × режим: ожидаемый и фактический итог, "
          "метрики, нарушения, время). Чтобы проверить изменение жюри, поменяйте значение в JSON и запустите снова."]
    (OUT / "report.md").write_text("\n".join(L), encoding="utf-8")

    for m in MODES:
        s = summary[m]
        print(f"Режим {m}: оптимален {s['optimal']}/{n}, нарушений {s['violations']}, "
              f"проигрыш по срочности/массе/времени {s['lost_on_urgent']}/{s['lost_on_mass']}/{s['lost_on_time']}, "
              f"потеряно срочных {s['lost_urgent']}, {s['time_ms']} мс")
    print("B теряет срочную точку в:", ", ".join(sc["scenario"] for sc in b_losses) or "—")
    return rows, crow, summary


if __name__ == "__main__":
    main()

"""Большие смены: нейросеть (модель 2) против CP-SAT.

Размеры 30, 50, 100, 150, 200 точек; машин 3–15 (для 30 и 50 точек — не больше n/5), типы машин
из каталога — много одинаковых. Для каждой смены:
  · эталон — CP-SAT по этапам (срочные → масса → время), лимиты этапов 15 + 15 + 5 с,
    верхняя граница по срочным — доказанная граница первого этапа;
  · CP-SAT за 1 секунду — одна взвешенная цель;
  · нейросеть с бюджетом 1 секунда (генерация + доводка) и, для разбора, её лучший вариант до доводки.
Метрики: точное совпадение с эталоном по (срочные, масса, время); доля срочных от верхней границы;
масса относительно эталона; время; нарушения лимитов (reference.verify).

  python bigbench.py [смен_на_размер=12]   → results/bigbench.json, results/bigbench.md
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch

import reference
from bigshift import gen_big, fleet_size
from cpsat_ref import solve_lex, solve_weighted
from nn_planner import MODEL, Policy, Shift, solve_budget

ROOT = Path(__file__).resolve().parents[1]
SIZES = [30, 50, 100, 150, 200]


def run(per):
    pol = Policy(); pol.load_state_dict(torch.load(MODEL)); pol.eval()
    torch.manual_seed(0)
    solve_budget(pol, Shift(gen_big(random.Random(0), 30, 3)))     # прогрев
    rows = []
    for n in SIZES:
        rng = random.Random(1000 + n)
        for r in range(per):
            k = fleet_size(rng, n)
            s = Shift(gen_big(rng, n, k))
            ref = solve_lex(s.st, (15, 15, 5))
            cp1 = solve_weighted(s.st, 1.0)
            nn_ = solve_budget(pol, s, 1.0)
            row = {"n": n, "k": k, "same_type_pairs": k - len({tuple(c) for c in s.cap.tolist()}),
                   "urgent_points": int(s.u.sum()),
                   "urgent_mass_to_cap": float((s.m * s.u).sum() / s.cap[:, 0].sum()),
                   "urgent_time_to_cap": float((s.t * s.u).sum() / s.cap[:, 1].sum()),
                   "ref": {"value": list(ref["value"]), "ub": ref["ub_urgent"], "stages": ref["stages"],
                           "proven": ref["proven"], "sec": ref["sec"]}}
            for name, a, sec in (("cpsat1", cp1["assign"], cp1["sec"]), ("nn", nn_["assign"], nn_["sec"]),
                                 ("nn_raw", nn_["raw"], None)):
                v = s.value(a)
                row[name] = {"value": [v[0], v[1], v[2]], "sec": sec,
                             "viol": len(reference.verify(s.st, s.to_plan(a)))}
            row["nn"]["samples"] = nn_["samples"]; row["nn"]["polished"] = nn_["polished"]
            rows.append(row)
            print(f"n={n} K={k}: эталон {ref['value']} (гр. {ref['ub_urgent']}, {'доказан' if ref['proven'] else 'не доказан'}, "
                  f"{ref['sec']:.1f} с) | CP-SAT 1с {cp1['value']} | сеть {row['nn']['value']} за {nn_['sec']:.2f} с "
                  f"({nn_['samples']} вар., доводка {nn_['polished']})", flush=True)
            json.dump(rows, open(ROOT / "results" / "bigbench.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rows


def key(v):
    return (v[0], v[1], -v[2])


def report(rows):
    names = {"cpsat1": "CP-SAT, 1 с", "nn": "Нейросеть, бюджет 1 с", "nn_raw": "Нейросеть без доводки"}
    L = ["# Большие смены: нейросеть против CP-SAT", "",
         "Эталон — CP-SAT по этапам (срочные → масса → время; 15 + 15 + 5 с; одинаковые машины упорядочены по загрузке). "
         "Верхняя граница срочных — доказанная граница первого этапа. «Совпадает» — равенство с эталоном по срочным, массе и времени; "
         "«лучше эталона» возможно, когда эталон не доказан. Смены и машины — `bigshift.py`; сеть обучалась только на 6–16 точках и 2–3 машинах.", "",
         "## Итог по размерам", "",
         "| Точек | Смен | Машин | Эталон доказан (все 3 этапа / срочные) | Модель | Совпадает с эталоном | Лучше эталона | Срочных от верхней границы: среднее / худшее | Масса к эталону | Время: среднее / макс | Нарушений |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in SIZES:
        R = [r for r in rows if r["n"] == n]
        if not R:
            continue
        pr = sum(r["ref"]["proven"] for r in R); pu = sum(r["ref"]["stages"][0] == "оптимум доказан" for r in R)
        ks = f"{min(r['k'] for r in R)}–{max(r['k'] for r in R)}"
        for j, (mk, nm) in enumerate(names.items()):
            eq = sum(key(r[mk]["value"]) == key(r["ref"]["value"]) for r in R)
            bt = sum(key(r[mk]["value"]) > key(r["ref"]["value"]) for r in R)
            us = [r[mk]["value"][0] / r["ref"]["ub"] if r["ref"]["ub"] else 1.0 for r in R]
            ms = [r[mk]["value"][1] / r["ref"]["value"][1] for r in R]
            secs = [r[mk]["sec"] for r in R if r[mk]["sec"] is not None]
            tcol = f"{np.mean(secs):.2f} / {max(secs):.2f} с" if secs else "—"
            head = f"| {n} | {len(R)} | {ks} | {pr}/{len(R)} / {pu}/{len(R)} |" if j == 0 else "| | | | |"
            L.append(f"{head} {nm} | {100 * eq / len(R):.0f}% | {bt} | {100 * np.mean(us):.1f}% / {100 * min(us):.1f}% | "
                     f"{100 * np.mean(ms):.1f}% | {tcol} | {sum(r[mk]['viol'] for r in R)} |")
        L.append(f"| | | | эталон: время | {np.mean([r['ref']['sec'] for r in R]):.1f} / {max(r['ref']['sec'] for r in R):.1f} с | | | | | | |")
    L += ["", "## При равном времени: CP-SAT 1 с против нейросети (бюджет 1 с), смена за сменой", "",
          "| Точек | Сеть лучше | Одинаково | CP-SAT лучше | Разница в срочных (сеть − CP-SAT): среднее |", "|---|---|---|---|---|"]
    for n in SIZES:
        R = [r for r in rows if r["n"] == n]
        if not R:
            continue
        w = sum(key(r["nn"]["value"]) > key(r["cpsat1"]["value"]) for r in R)
        e = sum(key(r["nn"]["value"]) == key(r["cpsat1"]["value"]) for r in R)
        d = np.mean([r["nn"]["value"][0] - r["cpsat1"]["value"][0] for r in R])
        L.append(f"| {n} | {w} | {e} | {len(R) - w - e} | {d:+.2f} |")
    (ROOT / "results" / "bigbench.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    per = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "report" else 12
    rows = json.load(open(ROOT / "results" / "bigbench.json", encoding="utf-8")) if "report" in sys.argv else run(per)
    report(rows)

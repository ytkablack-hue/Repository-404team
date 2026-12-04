"""До и после дообучения: v1 (6–16 точек) против v2 (дообучена на 30–200 точках).

Наборы:
  · малые: 150 смен 6–8 точек и 150 смен 14–16 (те же генераторы, что в прошлых проверках), эталон — точный оптимизатор;
  · крупные из прошлого замера: 60 смен bigbench (эталон CP-SAT 15+15+5 с и CP-SAT 1 с — из results/bigbench.json);
  · крупные новые: 25 смен (по 5 на 30/50/100/150/200 точек), сеть их не видела; эталон считается тут же
    (кэш results/bignew_ref.json).
Обе сети — с бюджетом 1 с (генерация + доводка), одинаковые настройки.
  python nn_compare.py   → results/nn_compare.md
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import random
from pathlib import Path

import numpy as np
import torch

import reference
from bigshift import gen_big, fleet_size
from cpsat_ref import solve_lex, solve_weighted
from nn_planner import Shift, load_policy, solve_budget
from nn_select import gen_shift

ROOT = Path(__file__).resolve().parents[1]
SIZES = [30, 50, 100, 150, 200]
key = lambda v: (v[0], v[1], -v[2])


def big_old():
    R = json.load(open(ROOT / "results" / "bigbench.json", encoding="utf-8"))
    out, i = [], 0
    for n in SIZES:
        rng = random.Random(1000 + n)
        for _ in range(12):
            k = fleet_size(rng, n); s = Shift(gen_big(rng, n, k))
            assert R[i]["n"] == n and R[i]["k"] == k
            out.append((s, R[i]["ref"], R[i]["cpsat1"]["value"])); i += 1
    return out


def big_new(per=5):
    cache = ROOT / "results" / "bignew_ref.json"
    C = json.load(open(cache, encoding="utf-8")) if cache.exists() else {}
    out = []
    for n in SIZES:
        rng = random.Random(9000 + n)
        for r in range(per):
            s = Shift(gen_big(rng, n, fleet_size(rng, n)))
            key_ = f"{n}-{r}"
            if key_ not in C:
                ref = solve_lex(s.st, (15, 15, 5)); cp1 = solve_weighted(s.st, 1.0)
                C[key_] = {"ref": {"value": list(ref["value"]), "ub": ref["ub_urgent"], "proven": ref["proven"],
                                   "sec": ref["sec"]}, "cpsat1": list(cp1["value"])}
                json.dump(C, open(cache, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print(f"  эталон {key_}: {ref['value']} (граница {ref['ub_urgent']})", flush=True)
            out.append((s, C[key_]["ref"], C[key_]["cpsat1"]))
    return out


def eval_big(pol, data):
    rows = []
    for s, ref, cp1 in data:
        torch.manual_seed(0)
        r = solve_budget(pol, s, 1.0); v = s.value(r["assign"])
        rows.append({"n": s.n, "v": v, "ref": ref["value"], "ub": ref["ub"], "cp1": cp1, "sec": r["sec"],
                     "viol": len(reference.verify(s.st, s.to_plan(r["assign"])))})
    return rows


def eval_small(pol, sizes, seed, N=150):
    rng = random.Random(seed); ok = lost = viol = 0; ts = []
    for _ in range(N):
        s = Shift(gen_shift(rng, rng.choice(sizes), rng.choice([2, 3])))
        torch.manual_seed(0)
        r = solve_budget(pol, s, 1.0); e = s.value(s.exact()); g = s.value(r["assign"])
        ok += g == e; lost += e[0] - g[0]; ts.append(r["sec"])
        viol += len(reference.verify(s.st, s.to_plan(r["assign"])))
    return {"opt": ok / N, "lost100": 100 * lost / N, "viol": viol, "ms": 1000 * float(np.mean(ts))}


def summarize(rows):
    out = {}
    for n in SIZES:
        R = [r for r in rows if r["n"] == n]
        out[n] = {"eq": np.mean([key(r["v"]) == key(r["ref"]) for r in R]),
                  "better_ref": sum(key(r["v"]) > key(r["ref"]) for r in R),
                  "share": np.mean([r["v"][0] / r["ub"] for r in R]), "worst": min(r["v"][0] / r["ub"] for r in R),
                  "mass": np.mean([r["v"][1] / r["ref"][1] for r in R]),
                  "w": sum(key(r["v"]) > key(r["cp1"]) for r in R), "t": sum(key(r["v"]) == key(r["cp1"]) for r in R),
                  "l": sum(key(r["v"]) < key(r["cp1"]) for r in R), "n_": len(R),
                  "cp_share": np.mean([r["cp1"][0] / r["ub"] for r in R]),
                  "sec": np.mean([r["sec"] for r in R]), "maxsec": max(r["sec"] for r in R), "viol": sum(r["viol"] for r in R)}
    return out


def main():
    print("эталоны для новых крупных смен…", flush=True)
    new = big_new(); old = big_old()
    res = {}
    for ver in ("v1", "v2"):
        pol = load_policy(ver)
        res[ver] = {"small68": eval_small(pol, [6, 7, 8], 101), "small1416": eval_small(pol, [14, 15, 16], 202),
                    "old": summarize(eval_big(pol, old)), "new": summarize(eval_big(pol, new))}
        print(ver, "готово", flush=True)
    ft = json.load(open(ROOT / "results" / "nn_finetune.json", encoding="utf-8"))
    L = ["# Дообучение нейросети на крупных сменах: до (v1) и после (v2)", "",
         "v1 — обучена на 6–16 точках, 2–3 машинах (признаки размера обрезаны до обучающего диапазона). "
         "v2 — дообучена с весов v1 на " + f"{sum(1 for _ in open(ROOT / 'data' / 'train_big.jsonl', encoding='utf-8')) - 40}"
         " крупных сменах (30–200 точек, 70% тесных; разметка CP-SAT 2+1+0,5 с со стартом от плана v1) "
         "и 3000 малых сменах (точная разметка); признаки размера — относительные (точек на машину). "
         f"Выбрана эпоха {ft['chosen_epoch']}. Обе сети — бюджет 1 с (генерация + доводка).", "",
         "## Малые смены (эталон — точный оптимизатор)", "",
         "| Набор | Модель | Оптимальных | Потеряно срочных на 100 смен | Нарушений | мс на смену |", "|---|---|---|---|---|---|"]
    for k, nm in (("small68", "6–8 точек, 150 смен"), ("small1416", "14–16 точек, 150 смен")):
        for ver in ("v1", "v2"):
            x = res[ver][k]
            L.append(f"| {nm} | {ver} | {100 * x['opt']:.1f}% | {x['lost100']:.1f} | {x['viol']} | {x['ms']:.0f} |")
    for part, title in (("old", "Крупные смены из прошлого замера (60 смен, эталон CP-SAT 15+15+5 с)"),
                        ("new", "Новые крупные смены, которых сеть не видела (25 смен)")):
        L += ["", f"## {title}", "",
              "| Точек | Смен | Модель | Срочных от верхней границы: среднее / худшее | Совпадает с эталоном | Лучше эталона | Масса к эталону | Против CP-SAT 1 с: лучше / равно / хуже | CP-SAT 1 с: срочных от границы | Время: среднее / макс | Нарушений |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for n in SIZES:
            for ver in ("v1", "v2"):
                x = res[ver][part][n]
                L.append(f"| {n if ver == 'v1' else ''} | {x['n_'] if ver == 'v1' else ''} | {ver} | {100 * x['share']:.1f}% / {100 * x['worst']:.1f}% | "
                         f"{100 * x['eq']:.0f}% | {x['better_ref']} | {100 * x['mass']:.1f}% | {x['w']} / {x['t']} / {x['l']} | "
                         f"{100 * x['cp_share']:.1f}% | {x['sec']:.2f} / {x['maxsec']:.2f} с | {x['viol']} |")
    L += ["", "## Ход дообучения (быстрая проверка без доводки: лучший из 16 вариантов)", "",
          "| | Малые 14–16: оптимальных | 40 отложенных крупных: срочных к разметке |", "|---|---|---|",
          f"| v1 | {100 * ft['v1']['small_opt']:.1f}% | {100 * ft['v1']['big_share']:.1f}% |",
          f"| веса v1 + новые признаки, до обучения | {100 * ft['start_v2_features']['small_opt']:.1f}% | {100 * ft['start_v2_features']['big_share']:.1f}% |"]
    for e in ft["epochs"]:
        L.append(f"| эпоха {e['epoch']} (потеря {e['loss']:.3f}) | {100 * e['small_opt']:.1f}% | {100 * e['big_share']:.1f}% |")
    (ROOT / "results" / "nn_compare.md").write_text("\n".join(L), encoding="utf-8")
    json.dump(res, open(ROOT / "results" / "nn_compare.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    main()

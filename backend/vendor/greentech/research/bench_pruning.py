"""Замер отсечений: уровень 0 (только невыполнимые) / 1 (было) / 2 (стало).

Для каждой случайной смены (10–16 точек, 2–3 машины) все уровни решают одну и ту же задачу.
Сравниваются число рассмотренных вариантов (узлов поиска), число полностью оценённых планов,
время и ответ: план должен совпасть точно, включая правила ничьей.
Уровень 0 ограничен LIMIT узлами: если не уложился — помечается, а ответы сверяются между 1 и 2.

Запуск: python bench_pruning.py [смен_на_ячейку=6] [seed=2026]  → results/bench_pruning.{csv,md}
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import csv
import random
import statistics as stt
import sys
import time
from pathlib import Path

from optimizer import parse_points, optimize_fleet, SearchLimit, Fraction

LIMIT = 3_000_000
OUT = Path(__file__).resolve().parents[1] / "results"


def gen(rng, n, k, same=False):
    pts = parse_points([{"id": f"P{i:02d}", "fill_pct": rng.choice([40, 60, 75, 85, 90, 95]),
                         "mass_kg": rng.randint(5, 40), "time_min": rng.randint(5, 30)} for i in range(1, n + 1)])
    caps = [(Fraction(rng.randint(40, 100)), Fraction(rng.randint(30, 80))) for _ in range(k)]
    if same:
        caps = [caps[0]] * k
    return pts, caps


def run(pts, caps, level):
    st = {"limit": LIMIT} if level == 0 else {}
    t0 = time.perf_counter()
    try:
        a = optimize_fleet(pts, caps, level=level, stats=st)
        done = True
    except SearchLimit:
        a, done = None, False
    return {"plan": a, "done": done, "nodes": st["nodes"], "leaves": st["leaves"], "sec": time.perf_counter() - t0}


def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 2026)
    rows, mismatches = [], 0
    for fleet in ("разные", "одинаковые"):
     for k in (2, 3):
        for n in (10, 12, 14, 16):
            for r in range(per):
                pts, caps = gen(rng, n, k, fleet == "одинаковые")
                res = {lv: run(pts, caps, lv) for lv in (0, 1, 2)}
                same12 = res[1]["plan"] == res[2]["plan"]
                same0 = res[0]["plan"] == res[2]["plan"] if res[0]["done"] else None
                mismatches += (not same12) + (same0 is False)
                rows.append({"парк": fleet, "машин": k, "точек": n, "№": r + 1,
                             **{f"узлов L{lv}": res[lv]["nodes"] if res[lv]["done"] else f">{LIMIT}" for lv in (0, 1, 2)},
                             **{f"планов L{lv}": res[lv]["leaves"] for lv in (0, 1, 2)},
                             **{f"сек L{lv}": round(res[lv]["sec"], 4) for lv in (0, 1, 2)},
                             "L0 досчитал": res[0]["done"], "ответ L1=L2": same12, "ответ L0=L2": same0})
                print(f"{fleet} K={k} n={n} #{r + 1}: узлы {rows[-1]['узлов L0']} / {res[1]['nodes']} / {res[2]['nodes']}, "
                      f"сек {res[0]['sec']:.2f} / {res[1]['sec']:.3f} / {res[2]['sec']:.3f}, "
                      f"ответ {'=' if same12 and same0 is not False else '≠'}", flush=True)
    OUT.mkdir(exist_ok=True)
    with open(OUT / "bench_pruning.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    L = ["# Отсечения: замер", "",
         "L0 — только невыполнимые варианты; L1 — оценка по срочным и массе (было); "
         "L2 — точнее оценки (общие и по каждой машине) + отсечение по времени + симметрия одинаковых машин + стартовый план + порядок «срочные и тяжёлые вперёд» (стало).",
         f"Лимит L0: {LIMIT:,} узлов. Медианы по ячейке; «×» — во сколько раз L2 меньше.", "",
         "| Парк | Машин | Точек | Смен | L0 досчитал | Узлов L0 | Узлов L1 | Узлов L2 | L1/L2 × | Сек L0 | Сек L1 | Сек L2 | L1/L2 × по времени | Ответы совпали |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    med = lambda xs: stt.median(xs)
    for fleet in ("разные", "одинаковые"):
     for k in (2, 3):
        for n in (10, 12, 14, 16):
            c = [r for r in rows if r["парк"] == fleet and r["машин"] == k and r["точек"] == n]
            done0 = [r for r in c if r["L0 досчитал"]]
            n0 = f"{med([r['узлов L0'] for r in done0]):,.0f}" if len(done0) == len(c) else (f">{LIMIT:,}" if not done0 else f"{len(done0)} из {len(c)} в лимите")
            s0 = f"{med([r['сек L0'] for r in c]):.2f}" + ("" if len(done0) == len(c) else "+")
            n1, n2 = med([r["узлов L1"] for r in c]), med([r["узлов L2"] for r in c])
            s1, s2 = med([r["сек L1"] for r in c]), med([r["сек L2"] for r in c])
            ok = all(r["ответ L1=L2"] and r["ответ L0=L2"] is not False for r in c)
            L.append(f"| {fleet} | {k} | {n} | {len(c)} | {len(done0)}/{len(c)} | {n0} | {n1:,.0f} | {n2:,.0f} | "
                     f"{med([r['узлов L1'] / r['узлов L2'] for r in c]):.1f} | {s0} | {s1:.3f} | {s2:.3f} | "
                     f"{med([r['сек L1'] / max(r['сек L2'], 1e-9) for r in c]):.1f} | {'✅' if ok else '❌'} |")
    tot = lambda key: sum(r[key] for r in rows)
    L += ["", f"Всего по {len(rows)} сменам: узлов L1 {tot('узлов L1'):,}, L2 {tot('узлов L2'):,} "
              f"(в {tot('узлов L1') / tot('узлов L2'):.1f} раза меньше); время L1 {tot('сек L1'):.2f} с, "
              f"L2 {tot('сек L2'):.2f} с (в {tot('сек L1') / tot('сек L2'):.1f} раза быстрее).",
          f"L0 уложился в лимит в {sum(r['L0 досчитал'] for r in rows)} из {len(rows)} смен.",
          f"Несовпадений ответов: {mismatches}."]
    (OUT / "bench_pruning.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())

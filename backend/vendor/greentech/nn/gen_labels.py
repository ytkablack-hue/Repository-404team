"""Разметка крупных смен для дообучения: CP-SAT по этапам (2 + 1 + 0,5 с) со стартовым решением
от текущей сети (+ доводка). Проверено на 15 сменах прошлого замера: в среднем на 0,07 срочных
меньше полного эталона (15 + 15 + 5 с), масса 99,7% — при времени ~2,2 с вместо 10–35 с.

Смены: 30–200 точек, машин 3–15; 70% — тесные (срочный груз ≥ 1,5 грузоподъёмности парка).
Пишется построчно в data/train_big.jsonl; повторный запуск продолжает с места остановки.
  python gen_labels.py [число_смен=1000]
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import random
import sys
import time
from pathlib import Path

import torch

from bigshift import gen_big, fleet_size
from cpsat_ref import solve_lex
from nn_planner import MODEL, Policy, Shift, solve_budget

OUT = Path(__file__).resolve().parents[1] / "data" / "train_big.jsonl"


def tightness(st):
    urg = sum(p["mass_kg"] for p in st["points"] if p["fill_pct"] >= 85)
    return urg / sum(v["mass_kg"] for v in st["vehicles"])


def main(total):
    done = sum(1 for _ in open(OUT, encoding="utf-8")) if OUT.exists() else 0
    rng = random.Random(5000 + done)                 # непересекающиеся с тестами генераторы
    pol = Policy(); pol.load_state_dict(torch.load(MODEL)); pol.eval(); torch.manual_seed(done)
    t0 = time.time()
    with open(OUT, "a", encoding="utf-8") as f:
        for c in range(done, total):
            want_tight = rng.random() < 0.7
            while True:
                n = rng.randint(30, 200)
                st = gen_big(rng, n, fleet_size(rng, n))
                if not want_tight or tightness(st) >= 1.5:
                    break
            s = Shift(st)
            hint = solve_budget(pol, s, 1.0)["assign"]
            lab = solve_lex(st, (2, 1, 0.5), hint=hint)
            f.write(json.dumps({"shift": st, "assign": {str(i): k for i, k in lab["assign"].items()},
                                "value": lab["value"], "ub": lab["ub_urgent"], "tight": tightness(st)},
                               ensure_ascii=False) + "\n")
            f.flush()
            if (c + 1) % 50 == 0:
                el = time.time() - t0
                print(f"{c + 1}/{total}: {el / 60:.1f} мин, {el / (c + 1 - done):.2f} с/смену", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)

"""Дообучение нейросети на крупных сменах (разметка CP-SAT, gen_labels.py) + малых (точная разметка).

  · старт — веса модели v1; признаки размера — относительные (feat="v2");
  · обучение подражанием: правильный ход — любая точка размеченного плана, ещё не взятая, в свою машину;
  · малые смены 6–16 точек подмешиваются, чтобы сеть не разучилась их решать;
  · пакеты — из смен одного размера (без пустых позиций), ~3000 точек на пакет;
  · после каждой эпохи — проверка на отложенных крупных сменах и малых 14–16 точек; сохраняется
    лучшая эпоха по крупным при условии, что на малых не хуже исходной модели больше чем на 1 п.п.
  python nn_finetune.py [эпох=6]  → models/nn_planner_v2.pt, results/nn_finetune.json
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
import torch.nn as nn

from nn_planner import (MODEL, MODEL_V2, NEG, Policy, Shift, bc_states, collate, make, rollout_fast)

ROOT = Path(__file__).resolve().parents[1]
torch.set_num_threads(2)


def load_big(path):
    shifts, plans = [], []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        shifts.append(Shift(r["shift"])); plans.append({int(i): k for i, k in r["assign"].items()})
    return shifts, plans


def batches(states, tokens=3072, cap=256):
    by_n = {}
    for st in states:
        by_n.setdefault((st[0].n, st[0].k), []).append(st)
    out = []
    for (n, k), lst in by_n.items():
        random.shuffle(lst)
        b = max(1, min(cap, tokens // n))
        out += [lst[i:i + b] for i in range(0, len(lst), b)]
    random.shuffle(out)
    return out


def step(pol, opt, batch):
    S = collate([x[0] for x in batch])
    B, N = S["m"].shape; K = S["cap"].shape[1]
    asg = torch.zeros((B, N), dtype=torch.bool); rem = torch.zeros((B, K, 2), dtype=torch.float64)
    tgt = torch.zeros((B, N, K), dtype=torch.bool)
    for b, (s, ag, rm, tg) in enumerate(batch):
        asg[b, :s.n] = torch.tensor(ag); rem[b, :s.k] = torch.tensor(rm); tgt[b, :s.n, :s.k] = torch.tensor(tg)
    logits, valid = pol(S, asg, rem)
    tgt &= valid
    lf = logits.flatten(1)
    loss = (torch.logsumexp(lf, 1) - torch.logsumexp(lf.masked_fill(~tgt.flatten(1), NEG), 1)).mean()
    opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(pol.parameters(), 1.0); opt.step()
    return float(loss.detach())


def quick_eval(pol, small, small_ref, big, big_plans):
    """Быстро, без доводки: лучший из 16 вариантов. Малые — доля оптимальных; крупные — срочные к разметке."""
    pol.eval(); torch.manual_seed(0)
    ok = 0
    for s, r in zip(small, small_ref):
        out = rollout_fast(pol, s, 16, temp=1.5)
        best = max(out, key=lambda a: (s.u[a >= 0].sum(), s.m[a >= 0].sum(), -s.t[a >= 0].sum()))
        ok += s.value({i: int(k) for i, k in enumerate(best) if k >= 0}) == r
    share = []
    for s, p in zip(big, big_plans):
        out = rollout_fast(pol, s, 16, temp=1.0)
        share.append(max(s.u[a >= 0].sum() for a in out) / max(1, s.u[list(p)].sum()))
    pol.train()
    return ok / len(small), float(np.mean(share))


def main(epochs):
    random.seed(0); torch.manual_seed(0)
    t0 = time.time()
    big, bigp = load_big(ROOT / "data" / "train_big.jsonl")
    hold = 40
    big_tr, bigp_tr, big_va, bigp_va = big[hold:], bigp[hold:], big[:hold], bigp[:hold]
    small, smallp = make(random.Random(1), 3000, list(range(6, 17)))
    sva, svap = make(random.Random(2), 100, [14, 15, 16])
    sva_ref = [s.value(p) for s, p in zip(sva, svap)]
    states = bc_states(small, smallp, perms=2) + bc_states(big_tr, bigp_tr, perms=2)
    print(f"данные: крупных смен {len(big_tr)} (+{hold} на проверку), малых {len(small)}; "
          f"состояний {len(states)}; {time.time() - t0:.0f} с", flush=True)

    pol = Policy(feat="v2"); pol.load_state_dict(torch.load(MODEL)); pol.train()
    v1 = Policy(feat="v1"); v1.load_state_dict(torch.load(MODEL))
    base_small, base_big = quick_eval(v1, sva, sva_ref, big_va, bigp_va)
    s0, b0 = quick_eval(pol, sva, sva_ref, big_va, bigp_va)
    log = {"v1": {"small_opt": base_small, "big_share": base_big}, "start_v2_features": {"small_opt": s0, "big_share": b0}, "epochs": []}
    print(f"исходная модель v1: малые 14–16 оптимальных {100 * base_small:.1f}%, крупные срочных к разметке {100 * base_big:.1f}%", flush=True)
    print(f"веса v1 с новыми признаками до дообучения: малые {100 * s0:.1f}%, крупные {100 * b0:.1f}%", flush=True)
    opt = torch.optim.Adam(pol.parameters(), lr=3e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    best = None
    for ep in range(epochs):
        te = time.time(); losses = []
        for b in batches(states):
            losses.append(step(pol, opt, b))
        sched.step()
        sm, bg = quick_eval(pol, sva, sva_ref, big_va, bigp_va)
        log["epochs"].append({"epoch": ep + 1, "loss": float(np.mean(losses)), "small_opt": sm, "big_share": bg,
                              "sec": time.time() - te})
        ok_small = sm >= base_small - 0.01
        print(f"эпоха {ep + 1}: потеря {np.mean(losses):.4f}; малые {100 * sm:.1f}%, крупные {100 * bg:.1f}% "
              f"({time.time() - te:.0f} с){'' if ok_small else ' — малые просели'}", flush=True)
        if ok_small and (best is None or bg > best[0]):
            best = (bg, ep + 1)
            torch.save(pol.state_dict(), MODEL_V2)
    log["chosen_epoch"] = best[1] if best else None
    log["train_sec"] = time.time() - t0
    json.dump(log, open(ROOT / "results" / "nn_finetune.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"выбрана эпоха {log['chosen_epoch']}; всего {log['train_sec'] / 60:.0f} мин")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)

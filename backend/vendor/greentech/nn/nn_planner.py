"""Нейросетевой планировщик парка — вторая модель рядом с точной.

Как устроено
  · План строится по шагам: на каждом шаге сеть выбирает пару «точка → машина».
    Недопустимые пары (точка уже взята, не влезает по массе или времени) ЗАПРЕЩЕНЫ маской —
    нарушить лимит невозможно в принципе, штрафы за это не нужны.
    Рейс заканчивается сам, когда больше ничего не помещается (остановиться раньше никогда
    не выгодно: любая помещающаяся точка добавляет массу).
  · Сеть: трансформер над точками смены (каждая точка «видит» остальные и остатки машин) +
    оценка каждой пары «точка → машина».
  · Обучение:
      1) подражание точной модели (behaviour cloning): правильный ход — любая точка оптимального
         плана, ещё не взятая, в свою машину;
      2) DAgger: сеть сама строит планы, а точная модель в КАЖДОМ состоянии, куда сеть пришла,
         показывает лучшее продолжение — так сеть учится исправлять свои ошибки;
      3) дообучение с подкреплением без учителя: награда = срочные + масса (меньше веса) −
         время (ещё меньше веса), веса подобраны так, что порядок критериев кейса сохраняется;
         базовая линия — средняя награда нескольких попыток той же смены.
  · Ответ (модель 2): сеть строит 65 разных планов, каждый доводится быстрыми перестановками
    (local_search.py), берётся лучший по правилам кейса — точная модель при ответе не нужна.

  python nn_planner.py train   → models/nn_planner.pt, results/nn_planner_train.json
  python nn_planner.py test    → results/nn_planner.md (500 новых смен против точной модели)
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import math
import random
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

import reference
from optimizer import optimize_fleet, parse_points

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "nn_planner.pt"          # v1: обучена на 6–16 точках
MODEL_V2 = ROOT / "models" / "nn_planner_v2.pt"    # v2: дообучена на 30–200 точках, относительные признаки


def load_policy(version="v2"):
    pol = Policy(feat=version)
    pol.load_state_dict(torch.load(MODEL_V2 if version == "v2" else MODEL))
    pol.eval()
    return pol
torch.set_num_threads(2)
NEG = -1e9


# ---------------------------------------------------------------- смены → тензоры

class Shift:
    def __init__(self, st):
        self.st = st
        P = st["points"]; V = st["vehicles"]
        self.ids = [p["id"] for p in P]
        self.m = np.array([p["mass_kg"] for p in P], float); self.t = np.array([p["time_min"] for p in P], float)
        self.u = np.array([p["fill_pct"] >= st.get("urgent_threshold_pct", 85) for p in P], float)
        self.f = np.array([p["fill_pct"] for p in P], float) / 100
        self.cap = np.array([[v["mass_kg"], v["time_min"]] for v in V], float)
        self.n, self.k = len(P), len(V)
        self._pts = None

    def points(self):
        if self._pts is None:
            self._pts = parse_points(self.st["points"], self.st.get("urgent_threshold_pct", 85))
        return self._pts

    def exact(self, assigned=None, rem=None):
        """Оптимальное продолжение из состояния: dict индекс_точки -> машина."""
        pts = self.points()
        free = [p for i, p in enumerate(pts) if assigned is None or not assigned[i]]
        r = self.cap if rem is None else rem
        caps = [(Fraction(int(round(a))), Fraction(int(round(b)))) for a, b in r]
        a = optimize_fleet(free, caps)
        idx = {p: i for i, p in enumerate(self.ids)}
        return {idx[pid]: k for pid, k in a.items()}

    def value(self, assign):
        sel = list(assign)
        return (int(self.u[sel].sum()), float(self.m[sel].sum()), float(self.t[sel].sum()))

    def to_plan(self, assign):
        return {v["id"]: sorted(self.ids[i] for i, k in assign.items() if k == n) for n, v in enumerate(self.st["vehicles"])}


def collate(shifts):
    B = len(shifts); N = max(s.n for s in shifts); K = max(s.k for s in shifts)
    S = {"m": np.zeros((B, N)), "t": np.ones((B, N)), "u": np.zeros((B, N)), "f": np.zeros((B, N)),
         "pmask": np.zeros((B, N), bool), "cap": np.zeros((B, K, 2)), "vmask": np.zeros((B, K), bool)}
    for b, s in enumerate(shifts):
        S["m"][b, :s.n] = s.m; S["t"][b, :s.n] = s.t; S["u"][b, :s.n] = s.u; S["f"][b, :s.n] = s.f
        S["pmask"][b, :s.n] = True; S["cap"][b, :s.k] = s.cap; S["vmask"][b, :s.k] = True
    return {k: torch.tensor(v, dtype=torch.bool if v.dtype == bool else torch.float64) for k, v in S.items()}


def valid_mask(S, assigned, rem):
    return (S["pmask"] & ~assigned)[:, :, None] & S["vmask"][:, None, :] \
        & (S["m"][:, :, None] <= rem[:, None, :, 0] + 1e-9) & (S["t"][:, :, None] <= rem[:, None, :, 1] + 1e-9)


# ---------------------------------------------------------------- сеть

class Policy(nn.Module):
    def __init__(self, d=64, layers=2, feat="v1"):
        super().__init__()
        self.feat = feat
        self.pt = nn.Linear(9, d); self.gl = nn.Linear(7, d); self.ve = nn.Linear(5, d)
        lay = nn.TransformerEncoderLayer(d, 4, 128, dropout=0.0, batch_first=True)
        self.enc = nn.TransformerEncoder(lay, layers, enable_nested_tensor=False)
        self.head = nn.Sequential(nn.Linear(2 * d + 4, 64), nn.ReLU(), nn.Linear(64, 1))
        self.factorized = True
        self.size_clip = 1.0   # признаки размера смены не выходят за обучающий диапазон (≤16 точек, ≤3 машин)

    def forward(self, S, assigned, rem):
        f32 = lambda x: x.float()
        pm, vm = S["pmask"], S["vmask"]
        valid = valid_mask(S, assigned, rem)
        sm = (S["cap"][..., 0] * vm).amax(1, keepdim=True); st = (S["cap"][..., 1] * vm).amax(1, keepdim=True)
        rm = (rem[..., 0] * vm).sum(1, keepdim=True); rt = (rem[..., 1] * vm).sum(1, keepdim=True)
        cm = (S["cap"][..., 0] * vm).sum(1, keepdim=True); ct = (S["cap"][..., 1] * vm).sum(1, keepdim=True)
        m, t = S["m"], S["t"]
        dens = m / t; dens = dens / ((dens * pm).sum(1, keepdim=True) / pm.sum(1, keepdim=True))
        free = pm & ~assigned
        pf = torch.stack([S["u"], S["f"], m / sm, t / st, dens, assigned.double(), valid.any(-1).double(),
                          (m / (rm + 1e-6)).clamp(0, 3), (t / (rt + 1e-6)).clamp(0, 3)], -1)
        um = (m * S["u"] * free).sum(1, keepdim=True); ut = (t * S["u"] * free).sum(1, keepdim=True)
        nv = vm.sum(1, keepdim=True).double(); npt = pm.sum(1, keepdim=True).double()
        nfit = valid.any(-1).sum(1, keepdim=True).double()
        if self.feat == "v2":
            # v2: размер смены в относительной форме — точек на машину, помещающихся точек на машину;
            # срочная загрузка в логарифмической шкале без обрезки (в тесных сменах она 5–6 и выше)
            g = torch.cat([rm / cm, rt / ct, nfit / npt,
                           torch.log1p(um / (rm + 1e-6)) / math.log(9), torch.log1p(ut / (rt + 1e-6)) / math.log(9),
                           torch.log1p(npt / nv) / math.log(65), torch.log1p(nfit / nv) / math.log(65)], -1)
        else:
            g = torch.cat([rm / cm, rt / ct, nfit / npt,
                           (um / (rm + 1e-6)).clamp(0, 4), (ut / (rt + 1e-6)).clamp(0, 4),
                           (nv / 3.0).clamp(max=self.size_clip), (npt / 16.0).clamp(max=self.size_clip)], -1)
        capk = S["cap"].clamp(min=1e-6)
        vf = torch.stack([rem[..., 0] / sm, rem[..., 1] / st, rem[..., 0] / capk[..., 0], rem[..., 1] / capk[..., 1], vm.double()], -1)
        rk = rem[:, None, :, :]
        pair = torch.stack([(m[:, :, None] / (rk[..., 0] + 1e-6)).clamp(0, 3), (t[:, :, None] / (rk[..., 1] + 1e-6)).clamp(0, 3),
                            (rk[..., 0] - m[:, :, None]) / sm[:, :, None], (rk[..., 1] - t[:, :, None]) / st[:, :, None]], -1)
        h = self.enc(self.pt(f32(pf)) + self.gl(f32(g))[:, None],
                     src_key_padding_mask=None if bool(pm.all()) else ~pm)   # без пустых позиций маска не нужна
        v = self.ve(f32(vf))
        B, N, K = valid.shape
        if self.factorized:
            # первый слой головы = W·[h_i, v_k, pair] = W_h·h_i + W_v·v_k + W_p·pair + b:
            # точку и машину считаем по отдельности и складываем (то же самое, в разы быстрее)
            lin, act, out = self.head[0], self.head[1], self.head[2]
            d = h.shape[-1]
            Wh, Wv, Wp = lin.weight[:, :d], lin.weight[:, d:2 * d], lin.weight[:, 2 * d:]
            z = (h @ Wh.T)[:, :, None] + (v @ Wv.T)[:, None] + f32(pair) @ Wp.T + lin.bias
            logits = out(act(z)).squeeze(-1)
        else:
            x = torch.cat([h[:, :, None].expand(B, N, K, -1), v[:, None].expand(B, N, K, -1), f32(pair)], -1)
            logits = self.head(x).squeeze(-1)
        return logits.masked_fill(~valid, NEG), valid


# ---------------------------------------------------------------- построение планов

def rollout(pol, shifts, greedy_rows=None, sample=True, grad=False, record=False, temp=1.0):
    S = collate(shifts)
    B, N = S["m"].shape
    assigned = torch.zeros((B, N), dtype=torch.bool); rem = S["cap"].clone()
    assign = [dict() for _ in range(B)]
    logp = torch.zeros(B); states = []
    greedy_rows = torch.zeros(B, dtype=torch.bool) if greedy_rows is None else greedy_rows
    ctx = torch.enable_grad() if grad else torch.no_grad()
    with ctx:
        while True:
            logits, valid = pol(S, assigned, rem)
            alive = valid.flatten(1).any(1)
            if not alive.any():
                break
            flat = logits.flatten(1) / temp
            if record:
                for b in torch.nonzero(alive).flatten().tolist():
                    states.append((b, assigned[b].clone().numpy(), rem[b].clone().numpy()))
            g = flat.argmax(1)
            a = torch.distributions.Categorical(logits=flat).sample() if sample else g
            a = torch.where(greedy_rows, g, a)
            if grad:
                lp = torch.log_softmax(flat, 1).gather(1, a[:, None]).squeeze(1)
                logp = logp + torch.where(alive, lp, torch.zeros_like(lp))
            K = valid.shape[2]
            i, k = a // K, a % K
            for b in torch.nonzero(alive).flatten().tolist():
                ib, kb = int(i[b]), int(k[b])
                assign[b][ib] = kb; assigned[b, ib] = True
                rem[b, kb, 0] -= S["m"][b, ib]; rem[b, kb, 1] -= S["t"][b, ib]
    return assign, logp, states


def key(s, a):
    u, m, t = s.value(a)
    return (u, m, -t)


def solve(pol, s, samples=32):
    """Жадный план + samples сэмплированных; лучший по правилам кейса."""
    shifts = [s] * (samples + 1)
    gr = torch.zeros(samples + 1, dtype=torch.bool); gr[0] = True
    assign, _, _ = rollout(pol, shifts, greedy_rows=gr, sample=samples > 0)
    return max(assign, key=lambda a: key(s, a))


def solve_hybrid(pol, s, samples=64):
    """Модель 2: сеть строит samples+1 разных планов, каждый доводится быстрыми перестановками
    (local_search.improve), берётся лучший по правилам кейса. Лимиты не нарушаются: и сеть, и доводка
    работают только с допустимыми ходами."""
    from local_search import improve
    gr = torch.zeros(samples + 1, dtype=torch.bool); gr[0] = True
    cands, _, _ = rollout(pol, [s] * (samples + 1), greedy_rows=gr)
    uniq = {tuple(sorted(a.items())): a for a in cands}
    return max((improve(s.m, s.t, s.u, s.cap, a) for a in uniq.values()), key=lambda a: key(s, a))


# ---------------------------------------------------------------- обучение

def train_states(pol, opt, data, epochs, bs=256):
    """data: список (shift, assigned, rem, target(n,K)). Потеря: −log P(любой правильный ход)."""
    pol.train()
    for ep in range(epochs):
        random.shuffle(data)
        tot = 0.0
        for a in range(0, len(data), bs):
            batch = data[a:a + bs]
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
            tot += float(loss) * len(batch)
        print(f"    эпоха {ep + 1}: потеря {tot / len(data):.4f}", flush=True)


def target_from(s, completion):
    tg = np.zeros((s.n, s.k), bool)
    for i, k in completion.items():
        tg[i, k] = True
    return tg


def bc_states(shifts, plans, perms=3):
    out = []
    for s, plan in zip(shifts, plans):
        pairs = list(plan.items())
        for _ in range(perms):
            random.shuffle(pairs)
            ag = np.zeros(s.n, bool); rm = s.cap.copy()
            for t in range(len(pairs)):
                rest = dict(pairs[t:])
                out.append((s, ag.copy(), rm.copy(), target_from(s, rest)))
                i, k = pairs[t]; ag[i] = True; rm[k] -= (s.m[i], s.t[i])
    return out


def dagger_states(pol, shifts, bs=128, temp=1.0):
    out = []
    pol.eval()
    for a in range(0, len(shifts), bs):
        chunk = shifts[a:a + bs]
        _, _, states = rollout(pol, chunk, sample=True, record=True, temp=temp)
        for b, ag, rm in states:
            s = chunk[b]
            ag, rm = ag[:s.n], rm[:s.k]
            comp = s.exact(ag, rm)
            if comp:
                out.append((s, ag, rm, target_from(s, comp)))
    return out


def reward(s, a):
    u, m, t = s.value(a)
    return u + 0.99 * m / (s.m.sum() + 1) - 0.001 * t / (s.t.sum() + 1)


def rl_finetune(pol, opt, shifts, steps, bs=32, reps=8):
    pol.train()
    for it in range(steps):
        batch = random.sample(shifts, bs)
        rows = [s for s in batch for _ in range(reps)]
        assign, logp, _ = rollout(pol, rows, sample=True, grad=True)
        R = torch.tensor([reward(s, a) for s, a in zip(rows, assign)], dtype=torch.float32).view(bs, reps)
        adv = (R - R.mean(1, keepdim=True)).flatten()
        loss = -(adv * logp).mean()
        opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(pol.parameters(), 1.0); opt.step()
        if (it + 1) % 25 == 0:
            print(f"    шаг {it + 1}: средняя награда {float(R.mean()):.4f}", flush=True)


def evaluate(pol, shifts, refs, samples):
    pol.eval()
    opt = lost = 0
    for s, r in zip(shifts, refs):
        a = solve(pol, s, samples)
        g, e = s.value(a), s.value(r)
        opt += g == e; lost += e[0] - g[0]
    return opt / len(shifts), 100 * lost / len(shifts)


def make(rng, count, sizes, ks=(2, 3)):
    from nn_select import gen_shift
    shifts = [Shift(gen_shift(rng, rng.choice(sizes), rng.choice(ks))) for _ in range(count)]
    return shifts, [s.exact() for s in shifts]


def train():
    torch.manual_seed(0); random.seed(0)
    rng = random.Random(1)
    t0 = time.time()
    tr, trp = make(rng, 4000, list(range(6, 17)))
    va, vap = make(random.Random(2), 300, list(range(6, 17)))
    print(f"данные: {time.time() - t0:.0f} с", flush=True)
    pol = Policy(); opt = torch.optim.Adam(pol.parameters(), lr=1e-3)
    log = {}

    def stage(name):
        r = {f"S={sm}": evaluate(pol, va, vap, sm) for sm in (0, 16)}
        log[name] = {k: {"optimal": v[0], "lost_per_100": v[1]} for k, v in r.items()}
        print(f"  [{name}] валидация: " + "; ".join(f"{k}: оптимальных {100 * v[0]:.1f}%, потеряно срочных/100 {v[1]:.1f}"
                                                   for k, v in r.items()), flush=True)
        return r["S=16"][0]

    print("1) подражание точной модели", flush=True)
    data = bc_states(tr, trp)
    train_states(pol, opt, data, epochs=8)
    stage("подражание")
    print("2) DAgger: исправление собственных ошибок с подсказкой точной модели", flush=True)
    for rnd in range(3):
        new = dagger_states(pol, random.sample(tr, 2000))
        data += new
        print(f"  раунд {rnd + 1}: +{len(new)} состояний", flush=True)
        train_states(pol, opt, data, epochs=2)
        stage(f"DAgger {rnd + 1}")
    best = stage("после DAgger"); best_sd = {k: v.clone() for k, v in pol.state_dict().items()}
    print("3) дообучение с подкреплением (без учителя)", flush=True)
    opt_rl = torch.optim.Adam(pol.parameters(), lr=1e-4)
    for blk in range(3):
        rl_finetune(pol, opt_rl, tr, steps=50)
        sc = stage(f"RL {50 * (blk + 1)} шагов")
        if sc > best:
            best, best_sd = sc, {k: v.clone() for k, v in pol.state_dict().items()}
    pol.load_state_dict(best_sd)
    MODEL.parent.mkdir(exist_ok=True)
    torch.save(pol.state_dict(), MODEL)
    log["train_sec"] = time.time() - t0
    json.dump(log, open(ROOT / "results" / "nn_planner_train.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"готово за {time.time() - t0:.0f} с; лучшая валидация (S=16): {100 * best:.1f}%")


# ---------------------------------------------------------------- проверка на 500 новых сменах

def test():
    from nn_select import gen_shift
    pol = Policy(); pol.load_state_dict(torch.load(MODEL)); pol.eval()
    train_log = json.load(open(ROOT / "results" / "nn_planner_train.json", encoding="utf-8"))
    groups = {"Малые (6–8 точек)": ([6, 7, 8], 250, 101), "Большие (14–16 точек)": ([14, 15, 16], 250, 202),
              "Вне обучения: 20 точек": ([20], 100, 303), "Вне обучения: 30 точек": ([30], 60, 404)}
    variants = [("Нейросеть, жадно", lambda s: solve(pol, s, 0)),
                ("Нейросеть, лучший из 65", lambda s: solve(pol, s, 64)),
                ("**Модель 2: нейросеть (65 вариантов) + доводка**", lambda s: solve_hybrid(pol, s, 64))]
    res = {}
    for g, (sizes, cnt, seed) in groups.items():
        rng = random.Random(seed)
        shifts = [Shift(gen_shift(rng, rng.choice(sizes), rng.choice([2, 3]))) for _ in range(cnt)]
        ex_t, refs = [], []
        for s in shifts:
            t0 = time.perf_counter(); refs.append(s.exact()); ex_t.append(time.perf_counter() - t0)
        rows = {"Точная модель": {"optimal": 1.0, "lost": 0, "losing": 0, "gap": 0.0, "viol": 0, "t": ex_t}}
        for vname, fn in variants:
            opt = lost = losing = viol = 0; gaps, ts = [], []
            for s, r in zip(shifts, refs):
                t0 = time.perf_counter(); a = fn(s); ts.append(time.perf_counter() - t0)
                g_, e = s.value(a), s.value(r)
                opt += g_ == e; lost += e[0] - g_[0]; losing += e[0] > g_[0]
                gaps.append((e[1] - g_[1]) / e[1] if e[1] else 0)
                viol += len(reference.verify(s.st, s.to_plan(a)))
            rows[vname] = {
                "optimal": opt / cnt, "lost": lost, "losing": losing / cnt, "gap": float(np.mean(gaps)), "viol": viol, "t": ts}
        res[g] = (cnt, rows)
        print(g, "готово", {k: round(v["optimal"], 3) for k, v in rows.items()}, flush=True)

    tot500 = {}
    L = ["# Нейросетевой планировщик против точной модели", "",
         "Нейросеть строит план по шагам «точка → машина»; недопустимые ходы запрещены маской, поэтому лимиты "
         "не нарушаются никогда. Обучение: подражание точной модели → DAgger (точная модель подсказывает лучшее продолжение "
         "из состояний, куда пришла сама сеть) → дообучение с подкреплением. "
         "«Оптимален» — совпадает с точной моделью по срочным, массе и времени. Смены проверки не использовались в обучении.", "",
         "## Как менялась точность по этапам обучения (300 валидационных смен, 6–16 точек)", "",
         "| Этап | Жадно: оптимальных | Лучший из 17: оптимальных | Потеряно срочных на 100 смен (лучший из 17) |", "|---|---|---|---|"]
    for k, v in train_log.items():
        if k == "train_sec":
            continue
        L.append(f"| {k} | {100 * v['S=0']['optimal']:.1f}% | {100 * v['S=16']['optimal']:.1f}% | {v['S=16']['lost_per_100']:.1f} |")
    L += ["", f"Обучение заняло {train_log['train_sec'] / 60:.0f} мин на 2 ядрах процессора.", ""]
    for g, (cnt, rows) in res.items():
        L += [f"## {g}: {cnt} новых смен, 2–3 машины", "",
              "| Модель | Оптимальных планов | Потеряно срочных на 100 смен | Смен с потерей срочной | Недобор массы | Нарушений | Время: среднее | 95-й процентиль | максимум |",
              "|---|---|---|---|---|---|---|---|---|"]
        for m, x in rows.items():
            t = np.array(x["t"]) * 1000
            L.append(f"| {m} | {100 * x['optimal']:.1f}% | {100 * x['lost'] / cnt:.1f} | {100 * x['losing']:.1f}% | "
                     f"{100 * x['gap']:.2f}% | {x['viol']} | {t.mean():.1f} мс | {np.percentile(t, 95):.1f} мс | {t.max():.1f} мс |")
            if not g.startswith("Вне"):  # итог 500 = малые + большие
                a = tot500.setdefault(m, [0, 0, 0])
                a[0] += x["optimal"] * cnt; a[1] += x["lost"]; a[2] += cnt
        L.append("")
    L += ["## Итог на 500 новых сменах (250 малых + 250 больших)", "",
          "| Модель | Оптимальных планов | Потеряно срочных на 100 смен |", "|---|---|---|"]
    for m, (o, l, c) in tot500.items():
        L.append(f"| {m} | **{100 * o / c:.1f}%** | {100 * l / c:.1f} |")
    (ROOT / "results" / "nn_planner.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    {"train": train, "test": test}[sys.argv[1]]()


# ---------------------------------------------------------------- быстрая генерация для больших смен

def rollout_fast(pol, s, n_samples, temp=1.0, greedy_first=True):
    """n_samples планов для одной смены за один проход по шагам; ходы применяются векторно.
    Сэмплирование — трюк Гумбеля: argmax(logits/temp + шум Гумбеля). Строка 0 — жадная."""
    S1 = collate([s])
    B = n_samples
    S = {k: v.expand(B, *v.shape[1:]).contiguous() for k, v in S1.items()}
    N, K = s.n, s.k
    assigned = torch.zeros((B, N), dtype=torch.bool)
    rem = S["cap"].clone()
    out = torch.full((B, N), -1, dtype=torch.long)
    rows = torch.arange(B)
    with torch.inference_mode():
        while True:
            logits, valid = pol(S, assigned, rem)
            flat = logits.flatten(1)
            alive = valid.flatten(1).any(1)
            if not alive.any():
                break
            g = -torch.log(-torch.log(torch.rand_like(flat).clamp_min(1e-12)))
            noisy = flat / temp + g
            if greedy_first:
                noisy[0] = flat[0]
            a = noisy.argmax(1)
            i, k = a // K, a % K
            r, i, k = rows[alive], i[alive], k[alive]
            assigned[r, i] = True; out[r, i] = k
            rem[r, k, 0] -= S["m"][r, i]; rem[r, k, 1] -= S["t"][r, i]
    return out.numpy()


def assign_dict(vec):
    return {int(i): int(k) for i, k in enumerate(vec) if k >= 0}


def solve_budget(pol, s, budget=1.0):
    """Модель 2 для любых размеров: генерация порциями ~половину бюджета, затем доводка лучших
    вариантов (fast_ls), пока не кончится бюджет. Температура: 1.5 до 20 точек (иначе варианты
    повторяются), 1.0 для больших смен (подобрано на валидационных сменах)."""
    from fast_ls import improve_fast
    t0 = time.perf_counter()
    T = 1.5 if s.n <= 20 else 1.0
    chunk = 65 if s.n <= 20 else 8
    cands, first = [], True
    while True:
        cands += list(rollout_fast(pol, s, chunk, temp=T, greedy_first=first)); first = False
        if len(cands) >= 65 or time.perf_counter() - t0 > 0.5 * budget:
            break
    val = lambda r: (int(s.u[r >= 0].sum()), int(s.m[r >= 0].sum()), -int(s.t[r >= 0].sum()))
    uniq = sorted({tuple(r): r for r in cands}.values(), key=val, reverse=True)
    raw = uniq[0]; best = raw; done = 0
    for r in uniq:
        if done and time.perf_counter() - t0 > budget:
            break
        a, _ = improve_fast(s.m, s.t, s.u, s.cap, r); done += 1
        if val(a) > val(best):
            best = a
    return {"assign": assign_dict(best), "raw": assign_dict(raw), "samples": len(cands), "polished": done,
            "sec": time.perf_counter() - t0}

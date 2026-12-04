"""Гипотеза 2: решать «вывозить контейнер сегодня или ждать» нейросетью.

Модель (марковский процесс принятия решений, один контейнер):
  · утром известно заполнение f ∈ {0, 1, …, 100}%;
  · решение: вывезти (стоимость рейса c = 1, контейнер пуст) или ждать;
  · за день заполнение растёт на случайное X% (дискретизированное гамма-распределение
    со средним μ и коэффициентом вариации cv; X ≥ 0);
  · если к вечеру больше 100% — перелив: штраф p, контейнер остаётся полным (100%).
Цель — минимум средних затрат в день (рейсы + штрафы) на длинном горизонте.

Стратегии:
  1) правило кейса: вывозить при f ≥ 85%;
  2) лучший порог для этого типа контейнера (подбирается точно);
  3) нейросеть, обученная с подкреплением (итерации Q-функции на симуляции): одна сеть
     на все типы контейнеров, на вход — f, μ, cv, p/c; модель переходов ей неизвестна,
     она видит только сыгранные дни;
  4) точный оптимум: динамическое программирование (относительная итерация по ценностям).

Средние затраты каждой стратегии считаются ТОЧНО через стационарное распределение цепи Маркова
(без шума симуляции); одна стратегия дополнительно сверяется с прямой симуляцией.
Типы контейнеров для проверки не входили в обучение сети (там — случайные параметры).

  python nn_collect.py   → results/nn_collect.md
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.stats import gamma
from sklearn.neural_network import MLPRegressor

ROOT = Path(__file__).resolve().parents[1]
S = 101            # состояния 0..100
XMAX = 250


def growth_pmf(mu, cv):
    k = 1 / cv ** 2; scale = mu * cv ** 2
    x = np.arange(XMAX + 1)
    cdf = gamma.cdf(x + 0.5, k, scale=scale)
    pmf = np.diff(np.concatenate([[0.0], cdf]))
    pmf[-1] += 1 - cdf[-1]
    return pmf


def model(mu, cv, p):
    """P[a] — матрица переходов 101×101, R[a] — ожидаемые затраты дня, для a ∈ {0 ждать, 1 вывезти}."""
    pmf = growth_pmf(mu, cv)
    P = np.zeros((2, S, S)); R = np.zeros((2, S))
    for f in range(S):
        for a in (0, 1):
            start = 0 if a else f
            for x, q in enumerate(pmf):
                if q == 0:
                    continue
                g = start + x
                if g > 100:
                    P[a, f, 100] += q; R[a, f] += q * p
                else:
                    P[a, f, g] += q
            R[a, f] += a * 1.0
    return P, R


def optimal(P, R, tol=1e-11):
    """Относительная итерация по ценностям для задачи средних затрат."""
    h = np.zeros(S)
    for _ in range(200000):
        Q = R + P @ h                          # 2 × S
        hn = Q.min(0)
        g = hn[0]; hn = hn - g
        if np.abs(hn - h).max() < tol:
            break
        h = hn
    return Q.argmin(0)


def avg_cost(P, R, policy):
    Pp = P[policy, np.arange(S)]; Rp = R[policy, np.arange(S)]
    A = np.vstack([Pp.T - np.eye(S), np.ones(S)])
    b = np.zeros(S + 1); b[-1] = 1
    pi = np.linalg.lstsq(A, b, rcond=None)[0]
    pi = np.clip(pi, 0, None); pi /= pi.sum()
    trips = float(pi @ policy)
    return float(pi @ Rp), trips, float(pi @ Rp) - trips          # всего, рейсов/день, штрафы/день


def simulate(mu, cv, p, policy, days=400000, seed=0):
    rng = np.random.default_rng(seed)
    pmf = growth_pmf(mu, cv); xs = rng.choice(len(pmf), size=days, p=pmf)
    f, cost = 0, 0.0
    for x in xs:
        if policy[f]:
            cost += 1; f = 0
        g = f + x
        if g > 100:
            cost += p; g = 100
        f = g
    return cost / days


# ---------------------------------------------------------------- нейросеть: итерации Q-функции

def feats(f, mu, cv, ratio):
    return np.column_stack([f / 100, mu / 30, cv, np.log(ratio) / 4])


def train_fqi(seed=1, n=60000, iters=60, gamma_=0.98):
    rng = np.random.default_rng(seed)
    mu = rng.uniform(2, 30, n); cv = rng.uniform(0.2, 1.2, n); ratio = np.exp(rng.uniform(np.log(1.5), np.log(80), n))
    f = rng.integers(0, 101, n)
    k = 1 / cv ** 2; x = np.round(rng.gamma(k, mu * cv ** 2))        # сыгранный день: прирост
    nxt = np.stack([np.minimum(f + x, 100), np.minimum(x, 100)])      # ждать / вывезти
    cost = np.stack([(f + x > 100) * ratio, 1 + (x > 100) * ratio])
    X = feats(f, mu, cv, ratio)
    Xn = [feats(nxt[a], mu, cv, ratio) for a in (0, 1)]
    net = MLPRegressor(hidden_layer_sizes=(64, 64), max_iter=15, warm_start=True, random_state=seed,
                       learning_rate_init=1e-3)
    scale = 1 / (1 - gamma_)
    Y = (cost / scale).T
    net.fit(X, Y)
    for it in range(iters):
        qn = [net.predict(Xn[a]).min(1) for a in (0, 1)]
        Y = np.stack([cost[a] / scale + gamma_ * qn[a] for a in (0, 1)]).T
        net.fit(X, Y)
    return net


def nn_policy(net, mu, cv, ratio):
    f = np.arange(S)
    q = net.predict(feats(f, np.full(S, mu), np.full(S, cv), np.full(S, ratio)))
    return q.argmin(1).astype(int)


def threshold_policy(t):
    return (np.arange(S) >= t).astype(int)


def describe(policy):
    on = np.nonzero(policy)[0]
    if len(on) == 0:
        return "никогда"
    t = on[0]
    return f"≥{t}%" if (policy[t:] == 1).all() else "не пороговая"


def main():
    t0 = time.time()
    net = train_fqi()
    t_train = time.time() - t0
    rows = []
    for mu in (3, 8, 15, 25):
        for cv in (0.3, 1.0):
            for ratio in (2, 10, 50):
                P, R = model(mu, cv, ratio)
                opt = optimal(P, R)
                best_t = min(range(S + 1), key=lambda t: avg_cost(P, R, threshold_policy(t))[0])
                pol = {"Правило 85%": threshold_policy(85), "Лучший порог": threshold_policy(best_t),
                       "Нейросеть (RL)": nn_policy(net, mu, cv, ratio), "Точный оптимум (ДП)": opt}
                r = {"mu": mu, "cv": cv, "ratio": ratio}
                for name, pl in pol.items():
                    c, trips, pen = avg_cost(P, R, pl)
                    r[name] = {"cost": c, "trips": trips, "penalty": pen, "rule": describe(pl)}
                rows.append(r)
    # сверка точной оценки с прямой симуляцией
    P, R = model(15, 1.0, 10)
    pl = threshold_policy(85)
    sims = [simulate(15, 1.0, 10, pl, seed=sd) for sd in range(8)]
    check = (avg_cost(P, R, pl)[0], float(np.mean(sims)), 1.96 * float(np.std(sims, ddof=1)) / math.sqrt(len(sims)))

    names = ["Правило 85%", "Лучший порог", "Нейросеть (RL)", "Точный оптимум (ДП)"]
    gap = {n: [r[n]["cost"] / r["Точный оптимум (ДП)"]["cost"] - 1 for r in rows] for n in names}
    L = ["# Вывозить сегодня или ждать: правило 85%, нейросеть и точный оптимум", "",
         "Один контейнер. Утром известно заполнение; рейс стоит 1; за день заполнение растёт на случайную "
         "величину (гамма, среднее μ %/день, разброс cv); выше 100% — перелив, штраф p за каждый такой день. "
         "Средние затраты в день посчитаны точно через стационарное распределение. "
         f"Проверка точности расчёта: μ=15, cv=1.0, p=10, правило 85% — точно {check[0]:.4f}, "
         f"симуляция 8 × 400 000 дней {check[1]:.4f} ± {check[2]:.4f} (95%).",
         f"Нейросеть обучалась {t_train:.0f} с с подкреплением на 60 000 сыгранных днях случайных контейнеров "
         "(без знания модели), одна на все типы; ни один проверочный тип не совпадает с обучающими.", "",
         "## Итог по 24 типам контейнеров (μ ∈ {3, 8, 15, 25}, cv ∈ {0.3, 1.0}, p ∈ {2, 10, 50})", "",
         "| Стратегия | Переплата к оптимуму: средняя | медиана | худшая | Типов, где ≤1% от оптимума |",
         "|---|---|---|---|---|"]
    for n in names:
        g = np.array(gap[n])
        L.append(f"| {n} | {100 * g.mean():.1f}% | {100 * np.median(g):.1f}% | {100 * g.max():.1f}% | "
                 f"{int((g <= 0.01 + 1e-12).sum())} из {len(g)} |")
    L += ["", "## По типам контейнеров (затраты в день; в скобках — правило вывоза)", "",
          "| μ, %/день | cv | штраф p | Правило 85% | Лучший порог | Нейросеть | Точный оптимум | Рейсов/день (опт.) | Штраф/день: 85% → опт. |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        o = r["Точный оптимум (ДП)"]
        L.append(f"| {r['mu']} | {r['cv']} | {r['ratio']} | " +
                 " | ".join(f"{r[n]['cost']:.3f} ({r[n]['rule']})" for n in names) +
                 f" | {o['trips']:.3f} | {r['Правило 85%']['penalty']:.3f} → {o['penalty']:.3f} |")
    (ROOT / "results" / "nn_collect.md").write_text("\n".join(L), encoding="utf-8")
    json.dump(rows, open(ROOT / "results" / "nn_collect.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()

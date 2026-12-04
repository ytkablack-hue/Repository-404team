"""Быстрая доводка плана перестановками (без точного перебора).

Окрестность: добавить влезающую точку; заменить взятую точку одной или двумя невзятыми;
заменить две взятые одной; обменять точки между машинами; переложить точку в другую машину
и добавить на освободившееся место. Принимается любое улучшение по правилам кейса
(срочные → масса → время), повтор до остановки. План всегда остаётся выполнимым.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import itertools


def improve(m, t, u, cap, assign, max_rounds=50):
    n, K = len(m), len(cap)
    a = dict(assign)
    load = [[0.0, 0.0] for _ in range(K)]
    for i, k in a.items():
        load[k][0] += m[i]; load[k][1] += t[i]

    def fits(k, dm, dt):
        return load[k][0] + dm <= cap[k][0] + 1e-9 and load[k][1] + dt <= cap[k][1] + 1e-9

    def gain(add, rem):           # изменение ключа (срочные, масса, −время)
        return (sum(u[j] for j in add) - sum(u[i] for i in rem),
                sum(m[j] for j in add) - sum(m[i] for i in rem),
                -(sum(t[j] for j in add) - sum(t[i] for i in rem)))

    def better(g):
        return g > (0, 0, 0)

    for _ in range(max_rounds):
        free = [j for j in range(n) if j not in a]
        best = None
        # 1) добавить
        for j in free:
            for k in range(K):
                if fits(k, m[j], t[j]):
                    g = gain([j], [])
                    if best is None or g > best[0]:
                        best = (g, [], [(j, k)], [])
        # 2–4) замены внутри машины
        for i, k in a.items():
            for j in free:
                if fits(k, m[j] - m[i], t[j] - t[i]):
                    g = gain([j], [i])
                    if better(g) and (best is None or g > best[0]):
                        best = (g, [i], [(j, k)], [])
                for l in free:
                    if l > j and fits(k, m[j] + m[l] - m[i], t[j] + t[l] - t[i]):
                        g = gain([j, l], [i])
                        if better(g) and (best is None or g > best[0]):
                            best = (g, [i], [(j, k), (l, k)], [])
        for (i, k), (i2, k2) in itertools.combinations(a.items(), 2):
            if k != k2:
                continue
            for j in free:
                if fits(k, m[j] - m[i] - m[i2], t[j] - t[i] - t[i2]):
                    g = gain([j], [i, i2])
                    if better(g) and (best is None or g > best[0]):
                        best = (g, [i, i2], [(j, k)], [])
        # 5–6) переложить между машинами и добавить на освободившееся место
        for i, k in a.items():
            for k2 in range(K):
                if k2 == k or not fits(k2, m[i], t[i]):
                    continue
                for j in free:
                    if load[k][0] - m[i] + m[j] <= cap[k][0] + 1e-9 and load[k][1] - t[i] + t[j] <= cap[k][1] + 1e-9:
                        g = gain([j], [])
                        if best is None or g > best[0]:
                            best = (g, [i], [(j, k), (i, k2)], [])
        for (i, k), (j, k2) in itertools.combinations(a.items(), 2):
            if k == k2:
                continue
            # обмен i↔j, затем добавить точку l в одну из машин
            dk = (m[j] - m[i], t[j] - t[i])
            if not (fits(k, *dk) and fits(k2, -dk[0], -dk[1])):
                continue
            for l in free:
                for kk, extra in ((k, dk), (k2, (-dk[0], -dk[1]))):
                    if fits(kk, extra[0] + m[l], extra[1] + t[l]):
                        g = gain([l], [])
                        if best is None or g > best[0]:
                            best = (g, [i, j], [(j, k), (i, k2), (l, kk)], [])
        if best is None or not better(best[0]):
            break
        _, rem, add, _ = best
        for i in rem:
            k = a.pop(i); load[k][0] -= m[i]; load[k][1] -= t[i]
        for j, k in add:
            a[j] = k; load[k][0] += m[j]; load[k][1] += t[j]
        assert all(load[k][0] <= cap[k][0] + 1e-9 and load[k][1] <= cap[k][1] + 1e-9 for k in range(K))
    return a

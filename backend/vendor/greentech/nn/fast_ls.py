"""Быстрая доводка плана для больших смен: все изменения считаются по разнице.

Ценность точки — одно целое число v = W_u·срочная + W_m·масса − время, где W_m > Σвремени и
W_u > Σмассы·W_m. Поэтому сравнение сумм v совпадает с порядком критериев кейса
(срочные → масса → время). Выигрыш перестановки = Σv добавленных − Σv убранных; проверка
лимитов — только по остаткам затронутых машин. План целиком не пересчитывается.

Перестановки (для каждой — все варианты сразу, матрицами numpy):
  A  добавить свободную точку в машину;
  B  заменить взятую точку свободной в той же машине;
  C  переложить взятую точку в другую машину и добавить свободную на освободившееся место;
  D  заменить одну взятую двумя свободными;
  E  заменить две взятые из одной машины одной свободной;
  F  обменять две взятые точки между машинами и добавить свободную в одну из них.
Каждый раунд применяется лучшая улучшающая перестановка; конец — когда улучшений нет.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import numpy as np


def improve_fast(m, t, u, cap, assign_vec, max_rounds=500):
    m = np.asarray(m, np.int64); t = np.asarray(t, np.int64); u = np.asarray(u, np.int64)
    cap = np.asarray(cap, np.int64)
    a = np.array(assign_vec, np.int64)
    K = len(cap)
    Wm = int(t.sum()) + 1; Wu = (int(m.sum()) + 1) * Wm
    v = Wu * u + Wm * m - t
    load = np.zeros((K, 2), np.int64)
    np.add.at(load, (a[a >= 0], 0), m[a >= 0]); np.add.at(load, (a[a >= 0], 1), t[a >= 0])
    assert (load <= cap).all()
    stats = {"rounds": 0, "moves": {}}

    for _ in range(max_rounds):
        rem = cap - load
        F = np.nonzero(a < 0)[0]; Sel = np.nonzero(a >= 0)[0]
        best_gain, best = 0, None
        if len(F) == 0:
            break
        mF, tF, vF = m[F], t[F], v[F]
        # A: добавить
        fitA = (mF[:, None] <= rem[None, :, 0]) & (tF[:, None] <= rem[None, :, 1])
        if fitA.any():
            g = np.where(fitA.any(1), vF, -1)
            j = int(g.argmax())
            if g[j] > best_gain:
                k = int(np.argmax(fitA[j]))
                best_gain, best = int(g[j]), ("A", [], [(F[j], k)])
        if len(Sel):
            kS = a[Sel]; mS, tS, vS = m[Sel], t[Sel], v[Sel]
            cm = rem[kS, 0] + mS; ct = rem[kS, 1] + tS          # ёмкость машины, если убрать точку
            fitB = (mF[None, :] <= cm[:, None]) & (tF[None, :] <= ct[:, None])      # |Sel| × |F|
            # B: заменить 1 на 1
            gB = np.where(fitB, vF[None, :] - vS[:, None], -1)
            idx = np.unravel_index(gB.argmax(), gB.shape)
            if gB[idx] > best_gain:
                i, j = Sel[idx[0]], F[idx[1]]
                best_gain, best = int(gB[idx]), ("B", [i], [(j, a[i])])
            # C: переложить i в другую машину + добавить j на её место
            canmove = (mS[:, None] <= rem[None, :, 0]) & (tS[:, None] <= rem[None, :, 1])
            canmove[np.arange(len(Sel)), kS] = False
            mv = canmove.any(1)
            if mv.any():
                gC = np.where(fitB & mv[:, None], vF[None, :], -1)
                idx = np.unravel_index(gC.argmax(), gC.shape)
                if gC[idx] > best_gain:
                    i, j = Sel[idx[0]], F[idx[1]]
                    k2 = int(np.argmax(canmove[idx[0]]))
                    best_gain, best = int(gC[idx]), ("C", [i], [(j, a[i]), (i, k2)])
            # D: заменить 1 на 2 (пары свободных точек, помещающихся вместе)
            for r, i in enumerate(Sel):
                cand = np.nonzero(fitB[r])[0]
                if len(cand) < 2:
                    continue
                mc, tc, vc = mF[cand], tF[cand], vF[cand]
                pair_ok = (mc[:, None] + mc[None, :] <= cm[r]) & (tc[:, None] + tc[None, :] <= ct[r])
                np.fill_diagonal(pair_ok, False)
                if not pair_ok.any():
                    continue
                gp = np.where(pair_ok, vc[:, None] + vc[None, :], -1)
                p, q = np.unravel_index(gp.argmax(), gp.shape)
                g = int(gp[p, q]) - int(v[i])
                if g > best_gain:
                    best_gain, best = g, ("D", [i], [(F[cand[p]], a[i]), (F[cand[q]], a[i])])
            # E: заменить 2 (из одной машины) на 1
            for k in range(K):
                ins = Sel[kS == k]
                if len(ins) < 2:
                    continue
                pm = m[ins][:, None] + m[ins][None, :]; pt = t[ins][:, None] + t[ins][None, :]
                pv = v[ins][:, None] + v[ins][None, :]
                iu = np.triu_indices(len(ins), 1)
                cmk = rem[k, 0] + pm[iu]; ctk = rem[k, 1] + pt[iu]
                fit = (mF[None, :] <= cmk[:, None]) & (tF[None, :] <= ctk[:, None])
                g = np.where(fit, vF[None, :] - pv[iu][:, None], -1)
                idx = np.unravel_index(g.argmax(), g.shape)
                if g[idx] > best_gain:
                    p, q = iu[0][idx[0]], iu[1][idx[0]]
                    best_gain, best = int(g[idx]), ("E", [ins[p], ins[q]], [(F[idx[1]], k)])
            # F: обмен между машинами + добавить свободную
            if K > 1 and len(Sel) > 1:
                dm = mS[None, :] - mS[:, None]; dt = tS[None, :] - tS[:, None]     # i получает j: Δ для машины i
                diff = kS[:, None] != kS[None, :]
                ok = diff & (dm <= rem[kS, 0][:, None]) & (dt <= rem[kS, 1][:, None]) \
                    & (-dm <= rem[kS, 0][None, :]) & (-dt <= rem[kS, 1][None, :])
                ok = np.triu(ok, 1)
                pi, pj = np.nonzero(ok)
                if len(pi):
                    # свободное место в машине точки i после обмена и в машине точки j
                    r1m = rem[kS[pi], 0] - dm[pi, pj]; r1t = rem[kS[pi], 1] - dt[pi, pj]
                    r2m = rem[kS[pj], 0] + dm[pi, pj]; r2t = rem[kS[pj], 1] + dt[pi, pj]
                    f1 = (mF[None, :] <= r1m[:, None]) & (tF[None, :] <= r1t[:, None])
                    f2 = (mF[None, :] <= r2m[:, None]) & (tF[None, :] <= r2t[:, None])
                    g = np.where(f1 | f2, vF[None, :], -1)
                    idx = np.unravel_index(g.argmax(), g.shape)
                    if g[idx] > best_gain:
                        p = idx[0]; i, j = Sel[pi[p]], Sel[pj[p]]
                        kk = a[i] if f1[idx] else a[j]
                        best_gain, best = int(g[idx]), ("F", [i, j], [(j, a[i]), (i, a[j]), (F[idx[1]], kk)])
        if best is None:
            break
        kind, rem_pts, add = best
        for i in rem_pts:
            load[a[i]] -= (m[i], t[i]); a[i] = -1
        for j, k in add:
            a[j] = k; load[k] += (m[j], t[j])
        assert (load <= cap).all(), kind
        stats["rounds"] += 1; stats["moves"][kind] = stats["moves"].get(kind, 0) + 1
    return a, stats

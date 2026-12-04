"""Независимое доказательство минимальности для restore.py.

Оракул ниже не использует ни optimizer.py, ни restore.py. Он один раз перебирает ВСЕ назначения
свободных точек («пропустить / машина 1..N»), сортирует их по полному ключу кейса
(срочные↓, масса↓, время↑, список ID, номера машин) и для любого лимита отвечает,
какой план оптимален: первый в этом порядке допустимый.

Для целочисленных данных все точки излома целые, а между соседними целыми набор допустимых
планов не меняется. Поэтому проверка КАЖДОЙ целой пары (Δm, Δt) от 0 до насыщения исчерпывающая:
  H = {(Δm, Δt) : при таком увеличении лимитов машины точка в оптимальном плане};
  ответ «только время» = min{Δt : (0, Δt) ∈ H}; «только масса» = min{Δm : (Δm, 0) ∈ H};
  парето-фронт = минимальные элементы H (нет другой пары из H, не большей по обеим координатам).
Совпадение с restore.py по всем трём — доказательство, что меньше добавить нельзя.

  python prove_restore.py               # поломка из кейса: подробный разбор
  python prove_restore.py --random 300  # плюс сверка на случайных сменах
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import itertools
import json
import random
import sys
from fractions import Fraction

from optimizer import Dispatcher, load_json
from restore import restore_options

Q = lambda x: Fraction(str(x))


class Oracle:
    def __init__(self, state):
        thr = Q(state["urgent_threshold_pct"])
        self.P = {p["id"]: (Q(p["mass_kg"]), Q(p["time_min"]), Q(p["fill_pct"]) >= thr) for p in state["points"]}
        self.V = [(v["id"], Q(v["mass_kg"]), Q(v["time_min"])) for v in state["vehicles"]]
        self.served = state["served"]
        fixed = {i for ids in self.served.values() for i in ids}
        self.free = sorted(i for i in self.P if i not in fixed)
        self.used = {v: (sum((self.P[i][0] for i in self.served.get(v, [])), Fraction(0)),
                         sum((self.P[i][1] for i in self.served.get(v, [])), Fraction(0))) for v, _, _ in self.V}
        vidx = {v[0]: n for n, v in enumerate(self.V)}
        plans = []
        for combo in itertools.product([None] + [v[0] for v in self.V], repeat=len(self.free)):
            plan = {v: list(self.served.get(v, [])) for v, _, _ in self.V}
            for i, v in zip(self.free, combo):
                if v:
                    plan[v].append(i)
            owner = {i: v for v, ids in plan.items() for i in ids}
            ids = sorted(owner)
            key = (-sum(self.P[i][2] for i in ids), -sum((self.P[i][0] for i in ids), Fraction(0)),
                   sum((self.P[i][1] for i in ids), Fraction(0)), ids, [vidx[owner[i]] for i in ids])
            load = {v: (sum((self.P[i][0] for i in x), Fraction(0)), sum((self.P[i][1] for i in x), Fraction(0)))
                    for v, x in plan.items()}
            added = {v: len(plan[v]) > len(self.served.get(v, [])) for v in plan}
            plans.append((key, plan, load, added))
        plans.sort(key=lambda x: x[0])
        self.plans = plans

    def optimum(self, vid, dm, dt):
        caps = {v: (m + dm, t + dt) if v == vid else (m, t) for v, m, t in self.V}
        for key, plan, load, added in self.plans:
            ok = True
            for v, (mc, tc) in caps.items():
                um, ut = self.used[v]
                if um > mc or ut > tc:           # лимит превышен выполненными: новых заездов нет
                    if added[v]:
                        ok = False; break
                elif load[v][0] > mc or load[v][1] > tc:
                    ok = False; break
            if ok:
                return plan

    def grid(self, vid, pid):
        sm = sum(self.P[i][0] for i in self.free) + self.used[vid][0]
        st = sum(self.P[i][1] for i in self.free) + self.used[vid][1]
        _, M, T = next(v for v in self.V if v[0] == vid)
        max_m, max_t = max(0, int(sm - M)), max(0, int(st - T))
        H = {(dm, dt) for dm in range(max_m + 1) for dt in range(max_t + 1)
             if any(pid in x for x in self.optimum(vid, dm, dt).values())}
        return H, max_m, max_t


def minimal(H):
    return sorted(p for p in H if not any(q != p and q[0] <= p[0] and q[1] <= p[1] for q in H))


def check(d, pid, verbose=False):
    st = {"urgent_threshold_pct": d.threshold, "vehicles": d.raw_vehicles, "points": d.raw_points,
          "served": {k: list(v) for k, v in d.served.items()}}
    orc = Oracle(st)
    got = restore_options(d, pid)
    problems = []
    for gv in got["vehicles"]:
        vid = gv["vehicle"]
        H, mm, mt = orc.grid(vid, pid)
        exp_t = min((dt for dm, dt in H if dm == 0), default=None)
        exp_m = min((dm for dm, dt in H if dt == 0), default=None)
        exp_f = minimal(H)
        g_t = gv["time_only"]["delta"]; g_m = gv["mass_only"]["delta"]
        g_f = [(int(f["dm"]), int(f["dt"])) for f in gv["pareto"]["front"]]
        ok = (g_t == exp_t, g_m == exp_m, g_f == exp_f)
        if not all(ok):
            problems.append((vid, {"время": (g_t, exp_t), "масса": (g_m, exp_m), "фронт": (g_f, exp_f)}))
        if verbose:
            print(f"\n{vid}: сетка Δm 0..{mm} кг × Δt 0..{mt} мин = {(mm + 1) * (mt + 1)} пар, "
                  f"в {len(H)} из них {pid} в оптимальном плане.")
            print(f"  только время: restore {g_t}, перебор {exp_t} {'✅' if ok[0] else '❌'}"
                  + ("" if exp_t is None else f"; при Δt = 0..{exp_t - 1} {pid} нет в плане ни разу"))
            print(f"  только масса: restore {g_m}, перебор {exp_m} {'✅' if ok[1] else '❌'}"
                  + ("" if exp_m is None else f"; при Δm = 0..{exp_m - 1} {pid} нет в плане ни разу"))
            print(f"  парето-фронт: restore {g_f}, перебор {exp_f} {'✅' if ok[2] else '❌'}")
            for a, b in exp_f:
                worse = [(x, y) for x in range(a + 1) for y in range(b + 1) if (x, y) != (a, b)]
                print(f"    ({a} кг, {b} мин): все {len(worse)} пар, не большие по обеим координатам, "
                      f"не возвращают {pid}: {'да' if not any(p in H for p in worse) else 'НЕТ'}")
            # где немонотонность
            if exp_t is not None:
                gaps = [dt for dt in range(exp_t, mt + 1) if (0, dt) not in H]
                if gaps:
                    print(f"  немонотонность: при Δt ∈ {gaps[:8]}{'…' if len(gaps) > 8 else ''} (≥ ответа) "
                          f"{pid} снова выпадает — двоичный поиск здесь дал бы неверный ответ")
    return problems


def case_from_file():
    d = Dispatcher.from_shift(load_json(paths.ROOT / "data" / "shift_fleet.json"))
    d.mark_served("A")
    d.set_limits("V2", time_min=25)
    print("Поломка из кейса: A у V1 выполнен, лимит V2 сокращён до 25 мин.")
    print("Было:", "; ".join(f"{v['id']}: {'+'.join(v['selected'])}" for v in d.prev_result["vehicles"]),
          "→ стало:", "; ".join(f"{v['id']}: {'+'.join(v['selected'])}" for v in d.result["vehicles"]))
    lost = d.lost_urgent()
    print("Потерянные срочные точки:", lost)
    bad = []
    for pid in lost:
        bad += check(d, pid, verbose=True)
    return bad


def random_check(n, seed=3):
    rng = random.Random(seed)
    done = fails = 0
    while done < n:
        k = rng.choice([1, 2, 2, 3])
        npts = rng.randint(2, {1: 6, 2: 5, 3: 4}[k])
        shift = {"urgent_threshold_pct": 85,
                 "vehicles": [{"id": f"V{j + 1}", "mass_kg": rng.randint(3, 15), "time_min": rng.randint(3, 15)} for j in range(k)],
                 "points": [{"id": rng.choice("ABCDEFGH") + str(i), "fill_pct": rng.choice([50, 85, 90]),
                             "mass_kg": rng.randint(1, 8), "time_min": rng.randint(1, 8)} for i in range(npts)]}
        d = Dispatcher.from_shift(shift)
        planned = [i for v in d.result["vehicles"] for i in v["selected"]]
        if planned and rng.random() < 0.6:
            d.mark_served(rng.choice(planned))
        v = rng.choice(d.raw_vehicles)
        d.set_limits(v["id"], **{rng.choice(["mass_kg", "time_min"]): rng.randint(0, 12)})
        urgent_out = [p["id"] for p in d.raw_points if p["fill_pct"] >= 85
                      and p["id"] not in d.result["selected"] and not any(p["id"] in x for x in d.served.values())]
        if not urgent_out:
            continue
        pid = (d.lost_urgent() or urgent_out)[0]
        probs = check(d, pid)
        done += 1
        if probs:
            fails += 1
            if fails <= 3:
                print("РАСХОЖДЕНИЕ:", json.dumps({"shift": shift, "served": d.served, "vehicles": d.raw_vehicles,
                                                  "point": pid, "problems": probs}, ensure_ascii=False, default=str))
    print(f"\nСлучайные смены: {done}, расхождений с независимым перебором: {fails}")
    return fails


if __name__ == "__main__":
    bad = case_from_file()
    print("\nИТОГ по поломке:", "✅ совпадает с перебором" if not bad else f"❌ {bad}")
    if "--random" in sys.argv:
        bad = bad or random_check(int(sys.argv[sys.argv.index("--random") + 1]))
    sys.exit(1 if bad else 0)

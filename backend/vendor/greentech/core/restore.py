"""Минимальное изменение лимитов, которое возвращает потерянную срочную точку в оптимальный план.

Постановка. В текущем состоянии смены (выполненные заезды зафиксированы) срочной точки p нет
в оптимальном плане. Для каждой машины k ищем, на сколько минимально поднять её лимиты, чтобы
ОПТИМАЛЬНЫЙ ПЛАН ПО ПРАВИЛАМ КЕЙСА (весь пересчёт, а не «просто влезает») снова включал p:
  · только время:  min Δt ≥ 0 при Δm = 0;
  · только масса:  min Δm ≥ 0 при Δt = 0;
  · комбинация:    все парето-минимальные пары (Δm, Δt): ни одну координату нельзя
                   уменьшить, не увеличив другую.

Почему ответ точный (это и есть доказательство «меньше нельзя»).
  1. Оптимальный план — функция от множества допустимых планов. Для машины k при лимите L
     план допустим, если сумма времени её точек ≤ L. Множество допустимых планов меняется только
     в точках, где L совпадает с суммой времени какого-то набора точек машины (выполненные +
     подмножество свободных). Между соседними такими значениями — т.е. на полуинтервале
     [b_i, b_{i+1}) — всё одинаково, и p в плане либо везде, либо нигде.
     Значит, достаточно проверить «точки излома» Δ = (выполненное + сумма подмножества) − лимит ≥ 0
     и Δ = 0, по возрастанию. Первая точка, где p в плане, — минимум; все меньшие проверены.
  2. Зависимость НЕ монотонна: при большем запасе оптимизатор может выбрать другой набор и снова
     выкинуть p. Поэтому двоичный поиск неверен, а полный проход по точкам излома — верен.
  3. Когда Δ не меньше суммы всех свободных точек, допустимое множество по этому лимиту перестаёт
     меняться. Если p нет в плане ни в одной точке излома до этого значения, то изменением только
     этого лимита вернуть её нельзя вообще.
  4. Для пар (Δm, Δt) то же самое на решётке «точки излома по массе × точки излома по времени».

Каждый ответ сопровождается свидетельством: план при найденном Δ и план в каждой проверенной
точке излома ниже ответа. Независимая проверка перебором по целочисленной сетке — prove_restore.py.
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/

from fractions import Fraction

from optimizer import Dispatcher, InputError, parse_points

ZERO = Fraction(0)


def _subset_sums(values):
    sums = {ZERO}
    for v in values:
        sums |= {s + v for s in sums}
    return sums


def _n(x):
    x = Fraction(x)
    return int(x) if x.denominator == 1 else float(x)


class Restorer:
    def __init__(self, d: Dispatcher, point_id: str):
        self.d = d
        self.pid = point_id
        pts = {p.id: p for p in parse_points(d.raw_points, d.threshold)}
        if point_id not in pts:
            raise InputError([("point", f"нет точки {point_id}")])
        if any(point_id in ids for ids in d.served.values()):
            raise InputError([("point", f"точка {point_id} уже выполнена")])
        self.pts = pts
        self.free = [p for i, p in pts.items() if not any(i in ids for ids in d.served.values())]
        self.cache = {}

    def plan(self, vid, dm, dt):
        """Полный пересчёт смены с лимитами машины vid, увеличенными на (dm, dt)."""
        key = (vid, dm, dt)
        if key not in self.cache:
            vs = [dict(v, mass_kg=_n(Fraction(str(v["mass_kg"])) + dm),
                       time_min=_n(Fraction(str(v["time_min"])) + dt)) if v["id"] == vid else dict(v)
                  for v in self.d.raw_vehicles]
            probe = Dispatcher(self.d.raw_points, vs, self.d.threshold,
                               served={k: list(x) for k, x in self.d.served.items()})
            self.cache[key] = probe.recalc()
        return self.cache[key]

    def hit(self, vid, dm, dt):
        return self.pid in self.plan(vid, dm, dt)["selected"]

    def breakpoints(self, vid):
        v = next(x for x in self.d.raw_vehicles if x["id"] == vid)
        done = [self.pts[i] for i in self.d.served.get(vid, [])]
        um = sum((p.mass for p in done), ZERO)
        ut = sum((p.time for p in done), ZERO)
        M, T = Fraction(str(v["mass_kg"])), Fraction(str(v["time_min"]))
        bm = sorted({um + s - M for s in _subset_sums([p.mass for p in self.free])} | {ZERO})
        bt = sorted({ut + s - T for s in _subset_sums([p.time for p in self.free])} | {ZERO})
        return [x for x in bm if x >= 0], [x for x in bt if x >= 0]

    def one_dim(self, vid, axis):
        bm, bt = self.breakpoints(vid)
        cands = bt if axis == "time" else bm
        below = []
        for c in cands:
            dm, dt = (ZERO, c) if axis == "time" else (c, ZERO)
            if self.hit(vid, dm, dt):
                return {"delta": c, "plan": self.plan(vid, dm, dt), "below": below, "checked": len(below) + 1}
            below.append((c, self.plan(vid, dm, dt)))
        return {"delta": None, "below": below, "checked": len(below), "saturation": cands[-1]}

    def pareto(self, vid):
        bm, bt = self.breakpoints(vid)
        front, best_dt, checked = [], None, 0
        for dm in bm:
            for dt in bt:
                if best_dt is not None and dt >= best_dt:
                    break
                checked += 1
                if self.hit(vid, dm, dt):
                    front.append({"dm": dm, "dt": dt, "plan": self.plan(vid, dm, dt)})
                    best_dt = dt
                    break
            if best_dt == 0:
                break
        return {"front": front, "checked": checked, "grid": (len(bm), len(bt))}


def restore_options(d: Dispatcher, point_id: str) -> dict:
    """Для каждой машины: минимум только по времени, только по массе и парето-фронт пар."""
    r = Restorer(d, point_id)
    out = {"point": point_id, "current_plan": d.result, "vehicles": []}
    if point_id in d.result["selected"]:
        out["already_in_plan"] = True
        return out
    for v in d.raw_vehicles:
        vid = v["id"]
        out["vehicles"].append({"vehicle": vid, "time_only": r.one_dim(vid, "time"),
                                "mass_only": r.one_dim(vid, "mass"), "pareto": r.pareto(vid)})
    return out


# ---------------------------------------------------------------- текстовый отчёт

def _plan_str(res):
    return "; ".join(f"{v['id']}: {'+'.join(v['selected']) or '—'} ({v['mass_kg']} кг/{v['time_min']} мин)"
                     for v in res["vehicles"]) + f" → срочных {res['urgent']}, {res['mass_kg']} кг"


def report(d: Dispatcher, point_id: str) -> str:
    o = restore_options(d, point_id)
    if o.get("already_in_plan"):
        return f"{point_id} уже в плане."
    L = [f"Точка {point_id}. Текущий план: {_plan_str(d.result)}"]
    for v in o["vehicles"]:
        vid = v["vehicle"]
        L.append(f"\n{vid}:")
        for axis, name, unit in (("time_only", "только время", "мин"), ("mass_only", "только масса", "кг")):
            x = v[axis]
            if x["delta"] is None:
                L.append(f"  {name}: невозможно. Проверены все {x['checked']} точек излома до +{_n(x['saturation'])} {unit}, "
                         f"дальше набор допустимых планов не меняется; {point_id} не попадает в оптимум ни в одной.")
            else:
                L.append(f"  {name}: +{_n(x['delta'])} {unit} → {_plan_str(x['plan'])}")
                for c, p in x["below"]:
                    L.append(f"      меньше нельзя: при +{_n(c)} {unit} оптимум {_plan_str(p)} — без {point_id}")
        fr = v["pareto"]["front"]
        if not fr:
            L.append("  комбинация: невозможно ни при каком увеличении лимитов этой машины.")
        else:
            L.append("  комбинация (парето-минимальные пары): " +
                     ", ".join(f"(+{_n(f['dm'])} кг, +{_n(f['dt'])} мин)" for f in fr))
            for f in fr:
                L.append(f"      (+{_n(f['dm'])} кг, +{_n(f['dt'])} мин) → {_plan_str(f['plan'])}")
    return "\n".join(L)


if __name__ == "__main__":
    # python restore.py смена.json [ID_точки]
    # Без ID — разбор для всех срочных точек, которых нет в текущем плане.
    import sys
    from optimizer import load_json
    d = Dispatcher.from_shift(load_json(sys.argv[1]))
    ids = sys.argv[2:] or [p["id"] for p in d.raw_points
                           if p["id"] not in d.result["selected"]
                           and float(p["fill_pct"]) >= float(d.threshold)
                           and not any(p["id"] in x for x in d.served.values())]
    if not ids:
        print("Все срочные точки уже в плане.")
    for pid in ids:
        print(report(d, pid), "\n")

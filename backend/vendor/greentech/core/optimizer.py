"""GreenTech: оптимизатор рейсов для парка из N машин (N >= 1).

Всё, что задаёт смену, лежит в JSON: точки, порог срочности, список машин
с их лимитами массы и времени. В коде нет ни одного числа из кейса.

Правила (для одной машины совпадают с правилами кейса «Студенческая лига»):
  каждая свободная точка либо пропускается, либо целиком уходит ОДНОЙ машине;
  в каждой машине сумма масс <= её лимита массы, сумма времени <= её лимита времени;
  план парка сравнивается лексикографически:
    1) больше срочных точек (заполнение >= порога, включительно);
    2) больше вывезенная масса;
    3) меньше суммарное время заездов всех машин;
    4) меньше отсортированный список выбранных ID (первый по алфавиту);
    5) (только при N > 1) меньше вектор «номер машины для каждой выбранной точки»
       — кейс для парка допускает любой оптимальный план, это правило лишь
       делает ответ детерминированным.

Перепланирование: выполненные заезды фиксируются за своей машиной, остальное
оптимизируется в пределах остатка лимитов. Если у машины уже затрачено больше
нового лимита — показывается превышение и новые заезды этой машине запрещены
(остальные машины планируются как обычно).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import product
from pathlib import Path

ZERO = Fraction(0)


# ---------------------------------------------------------------- данные и проверка ввода

@dataclass(frozen=True)
class Point:
    id: str
    mass: Fraction
    time: Fraction
    fill: Fraction
    urgent: bool
    name: str = ""
    material: str = ""


@dataclass(frozen=True)
class Vehicle:
    id: str
    mass_cap: Fraction
    time_cap: Fraction


class InputError(ValueError):
    """Ошибка ввода: список (поле, сообщение), чтобы показать, что исправить."""

    def __init__(self, errors: list[tuple[str, str]]):
        self.errors = errors
        super().__init__("; ".join(f"{f}: {m}" for f, m in errors))


def _num(value, field_name, errors):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        errors.append((field_name, "должно быть числом"))
        return None
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        errors.append((field_name, "должно быть числом"))
        return None


def parse_points(raw_points, threshold=85) -> list[Point]:
    errors, points, seen = [], [], set()
    thr = Fraction(str(threshold))
    for i, rp in enumerate(raw_points):
        pid = str(rp.get("id", "")).strip()
        tag = f"points[{i}]" + (f" ({pid})" if pid else "")
        if not pid:
            errors.append((f"{tag}.id", "ID не задан"))
        elif pid in seen:
            errors.append((f"{tag}.id", f"повтор ID «{pid}»"))
        seen.add(pid)
        fill = _num(rp.get("fill_pct"), f"{tag}.fill_pct", errors)
        mass = _num(rp.get("mass_kg"), f"{tag}.mass_kg", errors)
        time = _num(rp.get("time_min"), f"{tag}.time_min", errors)
        if fill is not None and not (0 <= fill <= 100):
            errors.append((f"{tag}.fill_pct", "заполнение должно быть в диапазоне 0–100%"))
        if mass is not None and mass <= 0:
            errors.append((f"{tag}.mass_kg", "масса партии должна быть больше 0"))
        if time is not None and time <= 0:
            errors.append((f"{tag}.time_min", "время заезда должно быть больше 0"))
        if fill is not None and mass is not None and time is not None:
            points.append(Point(pid, mass, time, fill, fill >= thr,
                                rp.get("name", ""), rp.get("material", "")))
    if errors:
        raise InputError(errors)
    return points


def parse_vehicles(raw_vehicles) -> list[Vehicle]:
    errors, out, seen = [], [], set()
    if not raw_vehicles:
        raise InputError([("vehicles", "нужна хотя бы одна машина")])
    for i, rv in enumerate(raw_vehicles):
        vid = str(rv.get("id", "")).strip()
        tag = f"vehicles[{i}]" + (f" ({vid})" if vid else "")
        if not vid:
            errors.append((f"{tag}.id", "ID машины не задан"))
        elif vid in seen:
            errors.append((f"{tag}.id", f"повтор ID машины «{vid}»"))
        seen.add(vid)
        m = _num(rv.get("mass_kg"), f"{tag}.mass_kg", errors)
        t = _num(rv.get("time_min"), f"{tag}.time_min", errors)
        if m is not None and m < 0:
            errors.append((f"{tag}.mass_kg", "лимит массы не может быть отрицательным"))
        if t is not None and t < 0:
            errors.append((f"{tag}.time_min", "лимит времени не может быть отрицательным"))
        if m is not None and t is not None:
            out.append(Vehicle(vid, m, t))
    if errors:
        raise InputError(errors)
    return out


def load_json(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalize_shift(shift: dict) -> dict:
    """Старый формат с одним "limits" превращается в парк из одной машины V1."""
    shift = dict(shift)
    if "vehicles" not in shift:
        lim = shift.pop("limits")
        shift["vehicles"] = [{"id": "V1", **lim}]
    return shift


# ---------------------------------------------------------------- ядро оптимизации

def _key(assign: dict[str, int], by_id: dict[str, Point]):
    """Ключ плана; меньше — лучше. assign: point_id -> индекс машины."""
    sel = [by_id[i] for i in assign]
    ids = sorted(assign)
    return (-sum(p.urgent for p in sel),
            -sum((p.mass for p in sel), ZERO),
            sum((p.time for p in sel), ZERO),
            ids,
            [assign[i] for i in ids])


class SearchLimit(Exception):
    """Превышен лимит рассмотренных вариантов (используется только в замерах)."""


def _scale(values):
    """Общий множитель, переводящий все дроби в целые (сравнения сохраняются, считать быстрее)."""
    from math import lcm
    m = 1
    for v in values:
        m = lcm(m, v.denominator)
    return m


def optimize_fleet(points: list[Point], caps: list[tuple[Fraction, Fraction] | None],
                   level: int = 2, stats: dict | None = None):
    """Точный оптимум назначения точек машинам.

    caps[k] = (остаток массы, остаток времени) машины k или None, если машине
    новые заезды запрещены. Возвращает dict point_id -> индекс машины.

    Поиск в глубину: каждая точка (по порядку ID) — «пропустить» или «машине k».
    level задаёт отсечения (ответ на всех уровнях один и тот же, меняется только скорость):
      0 — только невыполнимые варианты (машина не вмещает точку);
      1 — плюс верхняя оценка (срочные, масса): ветвь режется, если даже в лучшем
          случае она СТРОГО хуже найденного плана по этим двум критериям;
      2 — плюс (а) более точные оценки: срочных не больше, чем помещается самых лёгких
          и самых коротких срочных точек в суммарный остаток; масса не больше дробного
          рюкзака по суммарному остатку времени;
          (б) отсечение по времени: если оценка лишь сравнивается с лучшим планом,
          а время ветви уже не может быть меньше или равно его времени;
          (в) симметрия: если у машин j < k сейчас одинаковые остатки, вариант «точка → k»
          не рассматривается — зеркальный план с j и k местами совпадает по критериям 1–4
          и выигрывает по правилу 5 (меньший номер машины у первой отличающейся точки);
          (г) стартовый план от жадной эвристики, чтобы отсекать с первых шагов;
          (д) оценки (а) считаются ещё и по каждой машине отдельно, берётся меньшая;
          (е) порядок обхода: по ID, если есть машины с одинаковыми остатками (нужно для (в)),
              иначе сначала срочные и тяжёлые точки.
    Все отсечения режут только ветви, где нет плана не хуже найденного по полному ключу,
    поэтому ответ точный, включая правила ничьей.
    stats (если передан) получает: nodes — рассмотренные частичные варианты,
    leaves — полностью оценённые планы.
    """
    if stats is None:
        stats = {}
    stats.setdefault("nodes", 0); stats.setdefault("leaves", 0)
    open_k = [k for k, c in enumerate(caps) if c is not None]
    sm = _scale([p.mass for p in points] + [c[0] for c in caps if c])
    st = _scale([p.time for p in points] + [c[1] for c in caps if c])
    # целочисленные копии: (id, масса, время, срочная)
    allp = sorted(((p.id, int(p.mass * sm), int(p.time * st), p.urgent) for p in points), key=lambda x: x[0])
    rem0 = [None if c is None else (int(c[0] * sm), int(c[1] * st)) for c in caps]

    def fits(x, rem):
        return any(x[1] <= rem[k][0] and x[2] <= rem[k][1] for k in open_k)

    cand = [x for x in allp if fits(x, rem0)]
    # (е) порядок обхода. Симметрию (в) можно использовать только при обходе по ID, а она важна,
    # когда в парке есть машины с одинаковыми остатками. Иначе выгоднее решать сначала
    # срочные и тяжёлые точки: оценки быстро становятся точными. Ответ одинаков при любом порядке,
    # потому что листья сравниваются по полному ключу, а отсечения строгие.
    open_caps = [rem0[k] for k in open_k]
    smart = level >= 2 and len(set(open_caps)) == len(open_caps)
    if smart:
        cand.sort(key=lambda x: (not x[3], -x[1], x[2], x[0]))
    n = len(cand)
    best = [None, {}]

    def leaf_key(assign, u, m, t):
        ids = sorted(assign)
        return (-u, -m, t, ids, [assign[i] for i in ids])

    def consider(assign, u, m, t):
        stats["leaves"] += 1
        k = leaf_key(assign, u, m, t)
        if best[0] is None or k < best[0]:
            best[0], best[1] = k, dict(assign)

    if level >= 2:   # (г) стартовый план: срочные вперёд, тяжёлые вперёд, первой подходящей машине
        rem, a, u, m, t = list(rem0), {}, 0, 0, 0
        for x in sorted(cand, key=lambda x: (not x[3], -x[1], x[2], x[0])):
            for k in open_k:
                if x[1] <= rem[k][0] and x[2] <= rem[k][1]:
                    rem[k] = (rem[k][0] - x[1], rem[k][1] - x[2]); a[x[0]] = k
                    u += x[3]; m += x[1]; t += x[2]
                    break
        consider(a, u, m, t)
        stats["leaves"] -= 1   # стартовый план не считается проверенным вариантом поиска

    # порядки для оценок уровня 2 считаются один раз (точное сравнение дробей)
    by_ratio = sorted(cand, key=lambda x: (Fraction(x[1], x[2]), x[0]), reverse=True)
    urg_by_mass = sorted((x for x in cand if x[3]), key=lambda x: x[1])
    urg_by_time = sorted((x for x in cand if x[3]), key=lambda x: x[2])

    def bounds(rest, rem, u, m):
        if level == 1:
            ub_u = u + sum(x[3] for x in rest)
            ub_m = m + min(sum(rem[k][0] for k in open_k), sum(x[1] for x in rest))
            return ub_u, ub_m
        live = set(map(id, rest))
        tot_m = sum(rem[k][0] for k in open_k)
        tot_t = sum(rem[k][1] for k in open_k)
        cnt, acc = 0, 0                                  # сколько самых лёгких срочных влезает
        for x in urg_by_mass:
            if id(x) in live:
                if acc + x[1] > tot_m: break
                acc += x[1]; cnt += 1
        cnt_t, acc = 0, 0                                # и самых коротких
        for x in urg_by_time:
            if id(x) in live:
                if acc + x[2] > tot_t: break
                acc += x[2]; cnt_t += 1
        ub_u = u + min(cnt, cnt_t)
        pv_u = pv_m = 0                                  # те же оценки отдельно по каждой машине
        if True:
            for k in open_k:
                rm, rt = rem[k]
                c, a = 0, 0
                for x in urg_by_mass:
                    if id(x) in live and x[1] <= rm and x[2] <= rt:
                        if a + x[1] > rm: break
                        a += x[1]; c += 1
                c2, a = 0, 0
                for x in urg_by_time:
                    if id(x) in live and x[1] <= rm and x[2] <= rt:
                        if a + x[2] > rt: break
                        a += x[2]; c2 += 1
                pv_u += min(c, c2)
                f, T = 0, rt
                for x in by_ratio:
                    if T <= 0: break
                    if id(x) in live and x[1] <= rm and x[2] <= rt:
                        if x[2] <= T: f += x[1]; T -= x[2]
                        else: f += x[1] * T // x[2]; T = 0
                pv_m += min(rm, f)
            ub_u = min(ub_u, u + pv_u)
        frac, T, total = 0, tot_t, 0                     # дробный рюкзак: масса за остаток времени
        for x in by_ratio:
            if id(x) in live:
                total += x[1]
                if T <= 0:
                    continue
                if x[2] <= T:
                    frac += x[1]; T -= x[2]
                else:
                    frac += x[1] * T // x[2]; T = 0
        ub_m = m + min(tot_m, total, frac)
        ub_m = min(ub_m, m + pv_m)
        return ub_u, ub_m

    limit = stats.get("limit")
    deadline = stats.get("deadline")          # момент time.perf_counter(), после которого — SearchLimit

    def dfs(i, assign, rem, u, m, t):
        stats["nodes"] += 1
        if limit and stats["nodes"] > limit:
            raise SearchLimit
        if deadline and stats["nodes"] % 256 == 0 and time.perf_counter() > deadline:
            raise SearchLimit
        rest = [x for x in cand[i:] if fits(x, rem)]
        if level >= 1 and best[0] is not None:
            ub_u, ub_m = bounds(rest, rem, u, m)
            b = best[0]
            if (-ub_u, -ub_m) > b[:2]:
                return
            if level >= 2 and (-ub_u, -ub_m) == b[:2]:   # (б) догнать можно только равенством
                need_more = (u, m) != (-b[0], -b[1])
                lb_t = t + (min(x[2] for x in rest) if need_more and rest else 0)
                if need_more and not rest:
                    return
                if lb_t > b[2]:
                    return
        if not rest:
            consider(assign, u, m, t)
            return
        x = rest[0]
        j = cand.index(x, i) + 1
        seen = set()
        for k in open_k:                                   # отдать машине k
            mc, tc = rem[k]
            if x[1] <= mc and x[2] <= tc:
                if level >= 2 and not smart:               # (в) симметрия одинаковых остатков
                    if (mc, tc) in seen:
                        continue
                    seen.add((mc, tc))
                rem[k] = (mc - x[1], tc - x[2])
                assign[x[0]] = k
                dfs(j, assign, rem, u + x[3], m + x[1], t + x[2])
                del assign[x[0]]
                rem[k] = (mc, tc)
        dfs(j, assign, rem, u, m, t)                       # пропустить

    dfs(0, {}, list(rem0), 0, 0, 0)
    return best[1]


def optimize_fleet_bruteforce(points, caps):
    """Эталон из кейса: для каждой точки перебрать «пропустить / машина 1 / … / машина N»."""
    by_id = {p.id: p for p in points}
    choices = [None] + [k for k, c in enumerate(caps) if c is not None]
    best, best_key = {}, _key({}, by_id)
    for combo in product(choices, repeat=len(points)):
        load = [[ZERO, ZERO] for _ in caps]
        ok = True
        for p, k in zip(points, combo):
            if k is None:
                continue
            load[k][0] += p.mass; load[k][1] += p.time
            if load[k][0] > caps[k][0] or load[k][1] > caps[k][1]:
                ok = False; break
        if ok:
            a = {p.id: k for p, k in zip(points, combo) if k is not None}
            kk = _key(a, by_id)
            if kk < best_key:
                best, best_key = a, kk
    return best


def greedy_baseline(points, caps):
    """Базовый способ кейса: точки по порядку ID, каждая — первой машине (по номеру),
    у которой хватает обоих остатков. Для одной машины это «A, B, C, D по порядку»."""
    rem, assign = list(caps), {}
    for p in sorted(points, key=lambda p: p.id):
        for k, c in enumerate(rem):
            if c is not None and p.mass <= c[0] and p.time <= c[1]:
                rem[k] = (c[0] - p.mass, c[1] - p.time)
                assign[p.id] = k
                break
    return assign


# ---------------------------------------------------------------- диспетчер смены

def _f(x: Fraction):
    return int(x) if x.denominator == 1 else float(x)


@dataclass
class Dispatcher:
    """Состояние смены. Любое изменение пересчитывает весь план.
    При ошибке ввода состояние и последний корректный результат не меняются."""
    raw_points: list
    raw_vehicles: list
    threshold: float = 85
    served: dict = field(default_factory=dict)      # vehicle_id -> [point_id, ...]
    history: list = field(default_factory=list)     # журнал операций
    result: dict | None = None
    prev_result: dict | None = None                 # план до последнего изменения
    assign_fn: object = None    # своя функция назначения (free, caps) -> {id: k}; по умолчанию точная модель
    deadline_s: float | None = None   # лимит времени точной модели; превышен — SearchLimit

    @classmethod
    def from_shift(cls, shift: dict):
        shift = normalize_shift(shift)
        d = cls([dict(p) for p in shift["points"]], [dict(v) for v in shift["vehicles"]],
                shift.get("urgent_threshold_pct", 85))
        for vid, pids in shift.get("served", {}).items():
            d.served[vid] = list(pids)
        d.recalc()
        d._log("загрузка смены")
        return d

    def _log(self, action):
        r = self.result
        self.history.append({"action": action, "plan": {v["id"]: v["selected"] for v in r["vehicles"]},
                             "urgent": r["urgent"], "mass_kg": r["mass_kg"], "time_min": r["time_min"]})

    def _apply(self, action, raw_points=None, raw_vehicles=None, served=None):
        """Пробное применение: если ввод некорректен — откат, InputError наружу."""
        old = (self.raw_points, self.raw_vehicles, self.served, self.result)
        self.raw_points = raw_points if raw_points is not None else self.raw_points
        self.raw_vehicles = raw_vehicles if raw_vehicles is not None else self.raw_vehicles
        self.served = served if served is not None else self.served
        try:
            self.recalc()
        except InputError:
            self.raw_points, self.raw_vehicles, self.served, self.result = old
            raise
        self.prev_result = old[3]
        self._log(action)
        return self.result

    def lost_urgent(self):
        """Срочные точки, которые были в плане до последнего изменения и выпали после него
        (выполненные заезды не считаются: они всегда остаются в плане)."""
        if not self.prev_result:
            return []
        urgent = {p.id for p in parse_points(self.raw_points, self.threshold) if p.urgent}
        before = set(self.prev_result["selected"])
        return sorted((before - set(self.result["selected"])) & urgent)

    # --- действия диспетчера
    def set_limits(self, vehicle=None, **kw):
        if vehicle is None:
            if len(self.raw_vehicles) != 1:
                raise InputError([("vehicle", "укажите машину: в парке их несколько")])
            vehicle = self.raw_vehicles[0]["id"]
        if vehicle not in [v["id"] for v in self.raw_vehicles]:
            raise InputError([("vehicle", f"нет машины «{vehicle}»")])
        vs = [{**v, **kw} if v["id"] == vehicle else v for v in self.raw_vehicles]
        return self._apply(f"{vehicle}: лимиты {kw}", raw_vehicles=vs)

    def set_vehicles(self, raw_vehicles):
        return self._apply("изменён состав парка", raw_vehicles=[dict(v) for v in raw_vehicles])

    def set_points(self, raw_points):
        return self._apply("изменены показания точек", raw_points=[dict(p) for p in raw_points])

    def mark_served(self, point_id):
        owner = next((v["id"] for v in self.result["vehicles"] if point_id in v["selected"]), None)
        if owner is None:
            raise InputError([("served", f"точка {point_id} не входит в текущий план")])
        served = {k: list(v) for k, v in self.served.items()}
        if point_id not in served.setdefault(owner, []):
            served[owner].append(point_id)
        return self._apply(f"{owner}: заезд {point_id} выполнен", served=served)

    # --- расчёт
    def recalc(self):
        points = parse_points(self.raw_points, self.threshold)
        vehicles = parse_vehicles(self.raw_vehicles)
        by_id = {p.id: p for p in points}
        vids = [v.id for v in vehicles]

        errors, served_all = [], []
        for vid, pids in self.served.items():
            if pids and vid not in vids:
                errors.append(("vehicles", f"нельзя убрать машину {vid}: у неё есть выполненные заезды"))
            for pid in pids:
                if pid not in by_id:
                    errors.append(("points", f"нельзя удалить выполненную точку {pid}"))
                if pid in served_all:
                    errors.append(("served", f"точка {pid} отмечена выполненной дважды"))
                served_all.append(pid)
        if errors:
            raise InputError(errors)

        caps, per_v = [], []
        for v in vehicles:
            done = [by_id[p] for p in self.served.get(v.id, [])]
            um = sum((p.mass for p in done), ZERO)
            ut = sum((p.time for p in done), ZERO)
            om, ot = max(ZERO, um - v.mass_cap), max(ZERO, ut - v.time_cap)
            blocked = om > 0 or ot > 0
            caps.append(None if blocked else (v.mass_cap - um, v.time_cap - ut))
            per_v.append((v, done, um, ut, om, ot, blocked))

        free = [p for p in points if p.id not in served_all]
        if self.assign_fn is not None:
            assign = self.assign_fn(free, caps)
        elif self.deadline_s is not None:
            assign = optimize_fleet(free, caps, stats={"deadline": time.perf_counter() + self.deadline_s})
        else:
            assign = optimize_fleet(free, caps)
        exact = self.assign_fn is None

        vres, plans = [], []
        for k, (v, done, um, ut, om, ot, blocked) in enumerate(per_v):
            new = sorted((by_id[i] for i, kk in assign.items() if kk == k), key=lambda p: p.id)
            plan = sorted(done + new, key=lambda p: p.id)
            plans.append(plan)
            pm = sum((p.mass for p in plan), ZERO)
            pt = sum((p.time for p in plan), ZERO)
            notes = []
            if om: notes.append(f"превышение массы: загружено {_f(um)} кг при лимите {_f(v.mass_cap)} кг (+{_f(om)} кг)")
            if ot: notes.append(f"превышение времени: затрачено {_f(ut)} мин при лимите {_f(v.time_cap)} мин (+{_f(ot)} мин)")
            if blocked: notes.append("новые заезды запрещены")
            vres.append({
                "id": v.id, "limits": {"mass_kg": _f(v.mass_cap), "time_min": _f(v.time_cap)},
                "selected": [p.id for p in plan], "served": [p.id for p in done],
                "added": [p.id for p in new], "urgent": sum(p.urgent for p in plan),
                "mass_kg": _f(pm), "time_min": _f(pt),
                "left": {"mass_kg": _f(v.mass_cap - pm), "time_min": _f(v.time_cap - pt)},
                "remaining_after_served": {"mass_kg": _f(v.mass_cap - um), "time_min": _f(v.time_cap - ut)},
                "overflow": {"mass_kg": _f(om), "time_min": _f(ot)},
                "additions_blocked": blocked, "notes": notes,
            })

        # почему точка отложена — отдельно по каждой машине
        deferred = []
        for p in sorted(free, key=lambda p: p.id):
            if p.id in assign:
                continue
            why = {}
            for k, (v, done, um, ut, om, ot, blocked) in enumerate(per_v):
                if blocked:
                    why[v.id] = ["limit_exceeded"]; continue
                r = []
                if p.mass > v.mass_cap - um: r.append("alone_mass")
                if p.time > v.time_cap - ut: r.append("alone_time")
                if not r:
                    pm = sum((q.mass for q in plans[k]), ZERO)
                    pt = sum((q.time for q in plans[k]), ZERO)
                    if pm + p.mass > v.mass_cap: r.append("mass")
                    if pt + p.time > v.time_cap: r.append("time")
                if not r:
                    # у точной модели такого не бывает (лишняя точка добавила бы массу); у приближённой —
                    # честно говорим, что точка помещается, но модель её не взяла
                    assert not exact, f"{p.id} влезает в {v.id}, но не выбрана — нарушена оптимальность"
                    r = ["not_selected"]
                why[v.id] = r
            deferred.append({"id": p.id, "urgent": p.urgent, "blocked_by": why})

        allp = [p for pl in plans for p in pl]
        empty = not allp
        self.result = {
            "vehicles": vres,
            "selected": sorted(p.id for p in allp),
            "urgent": sum(p.urgent for p in allp),
            "mass_kg": _f(sum((p.mass for p in allp), ZERO)),
            "time_min": _f(sum((p.time for p in allp), ZERO)),
            "deferred": deferred,
            "empty": empty,
            "empty_reason": ("Нет доступных заездов: ни одна точка не помещается в остаток лимитов "
                             "ни одной машины даже по отдельности.") if empty else None,
            "input": {"points": [dict(p) for p in self.raw_points],
                      "vehicles": [dict(v) for v in self.raw_vehicles],
                      "served": {k: list(v) for k, v in self.served.items()},
                      "urgent_threshold_pct": self.threshold},
        }
        return self.result

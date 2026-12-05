"""Контрольные прогоны кейса GreenTech и генератор случайной смены для демонстрации.
Расчёт — тот же make_plan, что и у рабочего экрана; база данных не меняется."""
import random

from .api import initial
from .models import CompletedVisit, Point, Shift, Truck


def _single(mass, time, done_a=False):
    shift = initial("single")
    shift.trucks = [Truck(id="M1", mass_limit=mass, time_limit=time)]
    if done_a:
        shift.completed = [CompletedVisit(point_id="A", truck_id="M1", mass=30, time=15, fill=90, sequence=1)]
    return shift


def _fleet(v2_time=35, done_a=False):
    shift = initial("fleet")
    shift.trucks = [Truck(id="V1", mass_limit=30, time_limit=20), Truck(id="V2", mass_limit=45, time_limit=v2_time)]
    if done_a:
        shift.completed = [CompletedVisit(point_id="A", truck_id="V1", mass=30, time=15, fill=90, sequence=1)]
    return shift


def _g(v):
    return f"{float(v):g}"


def _describe(plan):
    parts = []
    for row in plan["trucks"]:
        ids = [v["point_id"] for v in row["completed"]] + list(row["planned"])
        extra = f" (выполнено {'+'.join(v['point_id'] for v in row['completed'])})" if row["completed"] else ""
        over = (f"; превышение {_g(row['excess_mass'])} кг / {_g(row['excess_time'])} мин, новые заезды запрещены"
                if float(row["excess_mass"]) > 0 or float(row["excess_time"]) > 0 else "")
        parts.append(f"{row['truck_id']}: {'+'.join(ids) or '—'}{extra}, {_g(row['mass'])} кг / {_g(row['time'])} мин{over}")
    return "; ".join(parts) + f" · всего {plan['urgent']} срочн., {_g(plan['mass'])} кг, {_g(plan['time'])} мин"


def _ids(plan, truck):
    row = next(r for r in plan["trucks"] if r["truck_id"] == truck)
    return [v["point_id"] for v in row["completed"]] + list(row["planned"])


def run_controls(make_plan, explain, compare_by_order):
    rows = []

    def add(rid, title, given, expected, plan, ok, note=""):
        rows.append(dict(id=rid, title=title, input=given, expected=expected,
                         actual=_describe(plan) + (f" · {note}" if note else ""), ok=bool(ok)))

    s = _single(50, 35); p = make_plan(s); text, _ = explain(s.model_dump(), p)
    c_blocked = any("масса" in t and "время" in t for t in text.get("C", []))
    add("КП-1", "Одна машина", "лимиты 50 кг и 35 мин",
        "A+B: 2 срочные, 50 кг, 35 мин; C не проходит ни по массе, ни по времени",
        p, _ids(p, "M1") == ["A", "B"] and p["urgent"] == 2 and p["mass"] == 50 and p["time"] == 35 and c_blocked,
        "C: " + " | ".join(text.get("C", [])))

    s = _single(50, 30); p = make_plan(s)
    add("КП-2", "Сокращение времени", "50 кг, время 30 мин", "A+D: 1 срочная, 40 кг, 25 мин",
        p, _ids(p, "M1") == ["A", "D"] and p["urgent"] == 1 and p["mass"] == 40 and p["time"] == 25)

    s = _single(50, 9); p = make_plan(s); _, empty = explain(s.model_dump(), p)
    add("КП-3", "Нет доступных заездов", "время 9 мин", "пустой план, итоги равны нулю, причина показана",
        p, _ids(p, "M1") == [] and p["mass"] == 0 and p["time"] == 0 and bool(empty), empty or "")

    s = _single(50, 30, done_a=True); p = make_plan(s)
    add("КП-4а", "Начатый рейс", "A выполнена, затем время 30 мин",
        "после A остаётся 20 кг и 15 мин, добавляется D: весь рейс A+D = 40 кг и 25 мин",
        p, _ids(p, "M1") == ["A", "D"] and p["mass"] == 40 and p["time"] == 25)

    s = _single(25, 30, done_a=True); p = make_plan(s)
    row = p["trucks"][0]
    add("КП-4б", "Лимит ниже загруженного", "A выполнена, лимит массы 25 кг",
        "превышение 5 кг, новые точки не добавляются",
        p, float(row["excess_mass"]) == 5 and row["planned"] == [])

    s = _single(45, 35); p = make_plan(s); base = compare_by_order(s)
    add("СР-1", "Сравнение с порядком A, B, C, D", "45 кг, 35 мин",
        "базовый порядок A+D (1 срочная); улучшенный B+C (2 срочные)",
        p, base == ["A", "D"] and _ids(p, "M1") == ["B", "C"] and p["urgent"] == 2,
        f"по порядку: {'+'.join(base)}")

    s = _single(50, 35); p = make_plan(s); base = compare_by_order(s)
    add("СР-2", "Смена, где способы равны", "50 кг, 35 мин", "оба способа дают A+B",
        p, base == ["A", "B"] and _ids(p, "M1") == ["A", "B"], f"по порядку: {'+'.join(base)}")

    s = _fleet(); p = make_plan(s)
    add("ДМ-1", "Две машины", "V1 30 кг / 20 мин, V2 45 кг / 35 мин",
        "V1 — A, V2 — B+C; 3 срочные, 75 кг",
        p, _ids(p, "V1") == ["A"] and _ids(p, "V2") == ["B", "C"] and p["urgent"] == 3 and p["mass"] == 75)

    s = _fleet(v2_time=25, done_a=True); p = make_plan(s)
    add("ДМ-2", "Поломка после старта", "A выполнена V1, лимит V2 сокращён до 25 мин",
        "V2 — C+D, 35 кг за 25 мин; смена 2 срочные, 65 кг; A сохранена в истории",
        p, _ids(p, "V1") == ["A"] and _ids(p, "V2") == ["C", "D"] and p["urgent"] == 2 and p["mass"] == 65)
    return dict(rows=rows, passed=sum(r["ok"] for r in rows), total=len(rows))


MATERIALS = ["Бумага", "Пластик", "Стекло", "Металл"]


def random_shift(points=8, vehicles=2, seed=None, tight=0.5):
    """Случайная смена: заполнение 40–100%, масса 5–30 кг, заезд 5–20 мин; лимиты машин — доля tight
    от суммарной массы/времени, делённая между машинами с разбросом ±30%."""
    points = max(1, min(200, int(points)))
    vehicles = max(1, min(8, int(vehicles)))
    seed = random.randrange(1, 10**6) if seed in (None, "") else int(seed)
    rng = random.Random(seed)
    pts = []
    for i in range(points):
        pts.append(Point(id=f"P{i + 1:03}" if points > 26 else chr(65 + i), name=f"Контейнер {i + 1}",
                         material=rng.choice(MATERIALS), fill=rng.choice([40, 55, 60, 70, 80, 84, 85, 88, 90, 95, 100]),
                         mass=rng.randint(5, 30), time=rng.randint(5, 20)))
    total_mass = sum(p.mass for p in pts); total_time = sum(p.time for p in pts)
    tight = max(0.1, min(1.5, float(tight)))
    trucks = [Truck(id=f"V{i + 1}", mass_limit=max(10, round(total_mass * tight / vehicles * rng.uniform(0.7, 1.3))),
                    time_limit=max(10, round(total_time * tight / vehicles * rng.uniform(0.7, 1.3)))) for i in range(vehicles)]
    shift = Shift(points=pts, trucks=trucks)
    def plural(n, one, few, many):
        return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
    meta = dict(demo_id="random", title=f"Случайная смена · {points} {plural(points, 'точка', 'точки', 'точек')} · "
                                       f"{vehicles} {plural(vehicles, 'машина', 'машины', 'машин')}",
                description=(f"seed {seed}; заполнение 40–100%, партии 5–30 кг, заезды 5–20 мин; лимиты машин ≈ "
                             f"{int(tight * 100)}% суммарной массы и времени. Тот же seed даёт ту же смену."),
                spatial_note="Учебное размещение и линии назначений; не GPS. Время берётся только из входных данных.",
                seed=seed)
    return shift, meta

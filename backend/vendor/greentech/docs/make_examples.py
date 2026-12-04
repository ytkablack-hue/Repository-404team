"""Генерирует реальные примеры запросов и ответов api.py для INTEGRATION.md → docs/examples/*.json.
    python docs/make_examples.py"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402
import copy, json  # noqa: E401,E402
from core import api  # noqa: E402

OUT = paths.ROOT / "docs" / "examples"
OUT.mkdir(parents=True, exist_ok=True)
D = lambda f: json.load(open(paths.ROOT / "data" / f, encoding="utf-8"))
P = [{k: v for k, v in p.items()} for p in D("shift_base.json")["points"]]


def save(name, request, response):
    for k in ("calc_ms",):                     # время зависит от машины — фиксируем, чтобы diff был стабильным
        if k in response:
            response[k] = 0.4
    if "modes" in response:
        for m in response["modes"].values():
            m["calc_ms"] = 0.3
    json.dump({"request": request, "response": response}, open(OUT / f"{name}.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


start = {"urgent_threshold_pct": 85, "vehicles": [{"id": "V1", "mass_kg": 50, "time_min": 35}], "points": P}
save("01_plan_start", {"shift": start}, api.plan(start))
fleet = {"urgent_threshold_pct": 85, "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20},
                                                  {"id": "V2", "mass_kg": 45, "time_min": 35}], "points": P}
p_fleet = api.plan(fleet)
save("02_plan_two_vehicles", {"shift": fleet}, copy.deepcopy(p_fleet))
bd = copy.deepcopy(fleet); bd["vehicles"][1]["time_min"] = 25; bd["served"] = {"V1": ["A"]}
prev_short = {"selected": p_fleet["selected"]}
save("03_plan_breakdown", {"shift": bd, "previous_plan": prev_short}, api.plan(bd, previous_plan=prev_short))
ov = copy.deepcopy(bd); ov["vehicles"][0]["mass_kg"] = 25
save("04_plan_overflow", {"shift": ov}, api.plan(ov))
bad = copy.deepcopy(fleet); bad["points"] = P + [{"id": "A", "fill_pct": 120, "mass_kg": 0, "time_min": 10}]
bad["vehicles"][1]["time_min"] = -5
save("05_error_input", {"shift": bad}, api.plan(bad))
one = {"urgent_threshold_pct": 85, "vehicles": [{"id": "V1", "mass_kg": 45, "time_min": 35}], "points": P}
save("06_compare_modes", {"shift": one}, api.compare_modes(one))
save("07_restore_breakdown", {"shift": bd, "previous_plan": prev_short}, api.restore(bd, previous_plan=prev_short))
plan_map = {v["id"]: v["selected"] for v in p_fleet["vehicles"]}
save("08_risk", {"shift": fleet, "plan": plan_map}, api.risk(fleet, plan_map))
print("примеры записаны в", OUT)


# ---- сборка INTEGRATION.md из шаблона: вставка примеров в компактном виде
def compact(x, ind=0, width=110):
    one = json.dumps(x, ensure_ascii=False)
    if len(one) + ind <= width or not isinstance(x, (dict, list)):
        return one
    pad = " " * (ind + 2)
    if isinstance(x, dict):
        items = [f'{pad}{json.dumps(k, ensure_ascii=False)}: {compact(v, ind + 2, width)}' for k, v in x.items()]
        return "{\n" + ",\n".join(items) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + compact(v, ind + 2, width) for v in x) + "\n" + " " * ind + "]"


tpl = (paths.ROOT / "docs" / "INTEGRATION.template.md").read_text(encoding="utf-8")
for f in sorted(OUT.glob("*.json")):
    ex = json.load(open(f, encoding="utf-8"))
    block = ("Запрос:\n\n```json\n" + compact(ex["request"]) + "\n```\n\nОтвет:\n\n```json\n" + compact(ex["response"]) + "\n```")
    tpl = tpl.replace(f"@@{f.stem}@@", block)
(paths.ROOT / "INTEGRATION.md").write_text(tpl, encoding="utf-8")
print("INTEGRATION.md собран")

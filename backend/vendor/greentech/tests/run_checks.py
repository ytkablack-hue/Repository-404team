"""Прогон контрольных сценариев из data/control_runs.json.

Для каждого шага с ожиданием печатает: вход -> ожидаемый результат -> что получилось.
Запуск:  python run_checks.py [путь_к_control_runs.json]
Код возврата 0, если все проверки прошли.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import sys
from fractions import Fraction
from pathlib import Path

from optimizer import Dispatcher, load_json, parse_points, parse_vehicles, greedy_baseline

LIM = {"mass": "масса", "time": "время", "alone_mass": "масса (не влезает даже одна)",
       "alone_time": "время (не влезает даже одна)", "limit_exceeded": "лимит уже превышен"}
FLEET_KEYS = ("selected", "urgent", "mass_kg", "time_min", "empty")
VEH_KEYS = ("selected", "served", "added", "mass_kg", "time_min", "overflow",
            "additions_blocked", "remaining_after_served")


def plan_str(ids):
    return "+".join(ids) if ids else "—"


def check(d, res, exp):
    fails = []
    for k in FLEET_KEYS:
        if k in exp and res[k] != exp[k]:
            fails.append(f"парк.{k}: ждали {exp[k]}, получили {res[k]}")
    vmap = {v["id"]: v for v in res["vehicles"]}
    for vid, vexp in exp.get("vehicles", {}).items():
        for k in VEH_KEYS:
            if k in vexp and vmap[vid][k] != vexp[k]:
                fails.append(f"{vid}.{k}: ждали {vexp[k]}, получили {vmap[vid][k]}")
    for pid, want in exp.get("deferred_reasons", {}).items():
        got = next((x["blocked_by"] for x in res["deferred"] if x["id"] == pid), None)
        if got != want:
            fails.append(f"причина отложения {pid}: ждали {want}, получили {got}")
    points = {p.id: p for p in parse_points(d.raw_points, d.threshold)}
    vehicles = parse_vehicles(d.raw_vehicles)
    vcap = {v.id: v for v in vehicles}
    for vid, combos in exp.get("combo_violations", {}).items():
        for combo, want in combos.items():
            sel = [points[i] for i in combo.split("+")]
            got = []
            if sum(p.mass for p in sel) > vcap[vid].mass_cap: got.append("mass")
            if sum(p.time for p in sel) > vcap[vid].time_cap: got.append("time")
            if got != want:
                fails.append(f"нарушения {combo} в {vid}: ждали {want}, получили {got}")
            res.setdefault("_combo", []).append(f"{combo} в {vid}: нарушает {', '.join(LIM[g] for g in got) or 'ничего'}")
    if "baseline" in exp:
        caps = [(v.mass_cap, v.time_cap) for v in vehicles]
        a = greedy_baseline(list(points.values()), caps)
        b = {"selected": sorted(a), "urgent": sum(points[i].urgent for i in a)}
        if b != exp["baseline"]:
            fails.append(f"базовый план: ждали {exp['baseline']}, получили {b}")
        res["_baseline"] = b
    for vid, pid in exp.get("history_has_served", {}).items():
        if not any(h["action"] == f"{vid}: заезд {pid} выполнен" for h in d.history):
            fails.append(f"в журнале нет записи о выполненном заезде {pid} машины {vid}")
        elif pid not in d.result["input"]["served"].get(vid, []):
            fails.append(f"заезд {pid} пропал из зафиксированных у {vid}")
        else:
            res["_history"] = [h["action"] for h in d.history]
    return fails


def describe(res):
    lines = [f"ПАРК: {plan_str(res['selected'])}; срочных {res['urgent']}, "
             f"{res['mass_kg']} кг, {res['time_min']} мин (сумма по машинам)"]
    for v in res["vehicles"]:
        s = (f"{v['id']} [{v['limits']['mass_kg']} кг/{v['limits']['time_min']} мин]: "
             f"{plan_str(v['selected'])} — {v['mass_kg']} кг, {v['time_min']} мин; "
             f"остаток {v['left']['mass_kg']} кг / {v['left']['time_min']} мин")
        if v["served"]:
            s += (f"; выполнено {plan_str(v['served'])}, добавлено {plan_str(v['added'])}, "
                  f"после выполненных доступно {v['remaining_after_served']['mass_kg']} кг / "
                  f"{v['remaining_after_served']['time_min']} мин")
        for n in v["notes"]:
            s += f"; {n}"
        lines.append(s)
    if res["deferred"]:
        multi = len(res["vehicles"]) > 1
        parts = []
        for x in res["deferred"]:
            why = "; ".join((f"{vid}: " if multi else "") + ", ".join(LIM[w] for w in ws)
                            for vid, ws in x["blocked_by"].items())
            parts.append(f"{x['id']}{' (срочная)' if x['urgent'] else ''} — {why}")
        lines.append("отложены: " + " | ".join(parts))
    if res["empty_reason"]:
        lines.append(res["empty_reason"])
    for c in res.get("_combo", []):
        lines.append(c)
    if "_baseline" in res:
        b = res["_baseline"]
        lines.append(f"базовый (по порядку ID): {plan_str(b['selected'])}, срочных {b['urgent']}")
    if "_history" in res:
        lines.append("журнал: " + " → ".join(res["_history"]))
    return "\n      ".join(lines)


def step_text(step):
    a = step["action"]
    if a == "set_limits":
        kw = ", ".join(f"{step[k]} {'кг' if k == 'mass_kg' else 'мин'}" for k in ("mass_kg", "time_min") if k in step)
        return f"{step['vehicle']}: лимит → {kw}"
    if a == "mark_served":
        return f"отметить {step['point']} выполненной"
    return "расчёт по исходным данным"


def main(path):
    path = Path(path)
    cfg = load_json(path)
    total = passed = 0
    for run in cfg["runs"]:
        shift = load_json(path.parent / run["shift"])
        d = Dispatcher.from_shift(shift)
        lim = ", ".join(f"{v['id']} {v['mass_kg']} кг/{v['time_min']} мин" for v in d.raw_vehicles)
        print(f"\n=== {run['id']} · {run['source']}\n    смена {run['shift']}: {lim}")
        for step in run["steps"]:
            a = step["action"]
            if a == "set_limits":
                res = d.set_limits(step["vehicle"], **{k: step[k] for k in ("mass_kg", "time_min") if k in step})
            elif a == "mark_served":
                res = d.mark_served(step["point"])
            elif a == "check":
                res = d.result
            else:
                raise ValueError(a)
            if "expect" not in step:
                print(f"  · {step_text(step)}")
                continue
            res = dict(res)
            total += 1
            fails = check(d, res, step["expect"])
            passed += not fails
            print(f"  · ВХОД:      {step_text(step)}")
            print(f"    ОЖИДАЛОСЬ: {step['expected_text']}")
            print(f"    ПОЛУЧЕНО:  {describe(res)}")
            print(f"    {'✅ PASS' if not fails else '❌ FAIL'}")
            for f in fails:
                print(f"      - {f}")
    print(f"\nИтог: {passed}/{total} проверок пройдено")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data" / "control_runs.json"))

"""Тест связки: все контрольные прогоны кейса через api.py (или через HTTP API backend).

    python tests/smoke_test.py                          # напрямую через core/api.py
    python tests/smoke_test.py --url http://localhost:8000          # через эндпоинты backend
    python tests/smoke_test.py --url http://localhost:8000 --stateful   # + хранение последнего корректного плана

Для каждого шага печатает «вход → ожидалось → получилось» и проверяет, что ответ соответствует
контракту из INTEGRATION.md (поля, типы, допустимые значения). Код возврата 0 — всё прошло.
HTTP: POST {url}/validate, /plan, /compare-modes, /restore, /risk с телом {"shift": ..., ...};
ответ — тот же JSON, что у функций api.py (статус 200 или 422 — тело читается в обоих случаях).
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402

import copy  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

ROOT = paths.ROOT
REASONS = {"mass", "time", "alone_mass", "alone_time", "limit_exceeded", "not_selected"}
NUM = (int, float)

# ---------------------------------------------------------------- контракт

LIM = {"mass_kg": NUM, "time_min": NUM}
VEHICLE = {"id": str, "limits": LIM, "selected": [str], "served": [str], "added": [str], "urgent": int,
           "mass_kg": NUM, "time_min": NUM, "left": LIM, "remaining_after_served": LIM, "overflow": LIM,
           "additions_blocked": bool, "notes": [str]}
DEFERRED = {"id": str, "urgent": bool, "blocked_by": dict, "explanation": str}
PLAN = {"ok": bool, "api_version": str, "model": str, "model_reason": str, "optimal_guaranteed": bool,
        "calc_ms": NUM, "vehicles": [VEHICLE], "selected": [str], "urgent": int, "mass_kg": NUM, "time_min": NUM,
        "deferred": [DEFERRED], "empty": bool, "empty_reason": (str, type(None)), "input": dict}
ERROR = {"ok": bool, "api_version": str, "errors": [{"field": str, "message": str}]}
SUMMARY = {"vehicles": [{"id": str, "selected": [str], "mass_kg": NUM, "time_min": NUM}], "selected": [str],
           "urgent": int, "mass_kg": NUM, "time_min": NUM}
MODE = {**SUMMARY, "calc_ms": NUM, "loss_vs_C": {"urgent": int, "mass_kg": NUM, "time_min": NUM}}
COMPARE = {"ok": bool, "api_version": str, "modes": {"A": MODE, "B": MODE, "C": MODE}, "best": str, "description": dict}
OPTION = {"add_mass_kg": NUM, "add_time_min": NUM, "new_limits": LIM, "plan": SUMMARY}
RESTORE = {"ok": bool, "api_version": str, "current": SUMMARY, "calc_ms": NUM, "note": str,
           "points": [{"id": str, "already_in_plan": bool, "vehicles": [{"vehicle": str, "pareto": [OPTION]}]}]}
RISK = {"ok": bool, "api_version": str, "plan": dict, "p_all_ok": NUM, "ci95": [NUM], "calc_ms": NUM, "model": dict,
        "vehicles": [{"vehicle": str, "p_mass_ok": NUM, "p_time_ok": NUM, "p_ok": NUM, "mass_kg_p95": NUM,
                      "time_min_p95": NUM, "limits": LIM}], "weakest": dict}


def conform(x, schema, path="ответ"):
    """Список нарушений контракта (пустой — всё хорошо)."""
    out = []
    if isinstance(schema, dict):
        if not isinstance(x, dict):
            return [f"{path}: ожидался объект, пришло {type(x).__name__}"]
        for k, sub in schema.items():
            if k not in x:
                out.append(f"{path}.{k}: поле отсутствует")
            else:
                out += conform(x[k], sub, f"{path}.{k}")
    elif isinstance(schema, list):
        if not isinstance(x, list):
            return [f"{path}: ожидался список, пришло {type(x).__name__}"]
        for i, e in enumerate(x):
            out += conform(e, schema[0], f"{path}[{i}]")
    else:
        types = schema if isinstance(schema, tuple) else (schema,)
        if isinstance(x, bool) and bool not in types:
            out.append(f"{path}: ожидалось {schema}, пришло bool")
        elif not isinstance(x, types):
            out.append(f"{path}: ожидалось {schema}, пришло {type(x).__name__}")
    return out


def plan_contract(r):
    e = conform(r, PLAN)
    if not e:
        if r["model"] not in ("exact", "nn_v2", "heuristic"):
            e.append(f"model: неизвестное значение {r['model']}")
        for d in r["deferred"]:
            for vid, rs in d["blocked_by"].items():
                if not set(rs) <= REASONS:
                    e.append(f"deferred.{d['id']}.{vid}: неизвестные причины {rs}")
        for v in r["vehicles"]:
            if not v["additions_blocked"] and (v["mass_kg"] > v["limits"]["mass_kg"] + 1e-9 or v["time_min"] > v["limits"]["time_min"] + 1e-9):
                e.append(f"{v['id']}: превышен лимит при незаблокированной машине")
        ids = [i for v in r["vehicles"] for i in v["selected"]]
        if len(ids) != len(set(ids)):
            e.append("точка назначена двум машинам")
    return e


# ---------------------------------------------------------------- транспорт

class Local:
    name = "напрямую через core/api.py"

    def __init__(self):
        from core import api
        self.api = api

    def call(self, fn, **kw):
        f = {"validate": self.api.validate, "plan": self.api.plan, "compare-modes": self.api.compare_modes,
             "restore": self.api.restore, "risk": self.api.risk}[fn]
        if fn == "risk" and "plan" in kw:
            kw["plan_"] = kw.pop("plan")
        return json.loads(json.dumps(f(**kw)))          # гарантирует, что ответ — чистый JSON


class Http:
    def __init__(self, url):
        self.url = url.rstrip("/"); self.name = f"через HTTP {self.url}"

    def call(self, fn, **kw):
        return self.post(f"/{fn}", kw)

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())


# ---------------------------------------------------------------- прогоны

class Report:
    def __init__(self):
        self.n = self.ok = 0

    def check(self, title, inp, expected, got_text, problems):
        self.n += 1; self.ok += not problems
        print(f"\n· {title}\n    ВХОД:      {inp}\n    ОЖИДАЛОСЬ: {expected}\n    ПОЛУЧЕНО:  {got_text}\n    "
              + ("✅ PASS" if not problems else "❌ FAIL\n      - " + "\n      - ".join(problems)))


def describe(r):
    if not r.get("ok"):
        return "ошибка: " + "; ".join(f"{e['field']}: {e['message']}" for e in r.get("errors", []))
    s = "; ".join(f"{v['id']}: {'+'.join(v['selected']) or '—'} ({v['mass_kg']} кг/{v['time_min']} мин"
                  + (f", превышение {v['overflow']}" if v["additions_blocked"] else "") + ")" for v in r["vehicles"])
    s += f" → срочных {r['urgent']}, {r['mass_kg']} кг, {r['time_min']} мин [{r['model']}, {r['calc_ms']} мс]"
    if r.get("lost_urgent"):
        s += f"; потеряны срочные: {r['lost_urgent']}"
    return s


def check_plan(r, exp, shift):
    p = plan_contract(r) if r.get("ok") else ["ответ ok=false: " + describe(r)]
    if p:
        return p
    for k in ("selected", "urgent", "mass_kg", "time_min", "empty"):
        if k in exp and r[k] != exp[k]:
            p.append(f"{k}: ждали {exp[k]}, получили {r[k]}")
    vm = {v["id"]: v for v in r["vehicles"]}
    for vid, ve in exp.get("vehicles", {}).items():
        for k, val in ve.items():
            if vm[vid].get(k) != val:
                p.append(f"{vid}.{k}: ждали {val}, получили {vm[vid].get(k)}")
    for pid, want in exp.get("deferred_reasons", {}).items():
        got = next((d["blocked_by"] for d in r["deferred"] if d["id"] == pid), None)
        if got != want:
            p.append(f"причина отложения {pid}: ждали {want}, получили {got}")
    pts = {x["id"]: x for x in shift["points"]}
    for vid, combos in exp.get("combo_violations", {}).items():
        lim = next(v for v in shift["vehicles"] if v["id"] == vid)
        for combo, want in combos.items():
            sel = [pts[i] for i in combo.split("+")]
            got = [k for k, f, c in (("mass", "mass_kg", "mass_kg"), ("time", "time_min", "time_min"))
                   if sum(x[f] for x in sel) > lim[c]]
            if got != want:
                p.append(f"{combo} в {vid}: ждали нарушение {want}, получили {got}")
    for vid, pid in exp.get("history_has_served", {}).items():
        if pid not in r["input"]["served"].get(vid, []):
            p.append(f"выполненный заезд {pid} у {vid} не сохранён во входе ответа")
    return p


def control_runs(t, rep):
    cfg = json.load(open(ROOT / "data" / "control_runs.json", encoding="utf-8"))
    for run in cfg["runs"]:
        sh = json.load(open(ROOT / "data" / run["shift"], encoding="utf-8"))
        if "limits" in sh:
            sh["vehicles"] = [{"id": "V1", **sh.pop("limits")}]
        sh["served"] = {}
        last = t.call("plan", shift=sh)
        for step in run["steps"]:
            a = step["action"]
            if a == "set_limits":
                for v in sh["vehicles"]:
                    if v["id"] == step["vehicle"]:
                        v.update({k: step[k] for k in ("mass_kg", "time_min") if k in step})
                txt = f"{step['vehicle']}: лимит → " + ", ".join(f"{step[k]} {'кг' if k == 'mass_kg' else 'мин'}"
                                                                for k in ("mass_kg", "time_min") if k in step)
            elif a == "mark_served":
                owner = next(v["id"] for v in last["vehicles"] if step["point"] in v["selected"])
                sh["served"].setdefault(owner, []).append(step["point"])
                txt = f"отметить {step['point']} выполненной ({owner})"
            else:
                txt = "расчёт по исходным данным"
            r = t.call("plan", shift=copy.deepcopy(sh), previous_plan=last)
            if "expect" in step:
                exp = step["expect"]
                probs = check_plan(r, exp, sh)
                if "baseline" in exp:
                    c = t.call("compare-modes", shift=copy.deepcopy(sh))
                    probs += conform(c, COMPARE)
                    b = c["modes"]["A"]
                    if {"selected": b["selected"], "urgent": b["urgent"]} != exp["baseline"]:
                        probs.append(f"режим A: ждали {exp['baseline']}, получили {b['selected']}, срочных {b['urgent']}")
                    got = describe(r) + f"; режим A: {'+'.join(b['selected'])}, срочных {b['urgent']}"
                else:
                    got = describe(r)
                rep.check(f"{run['id']} · {run['source']}", txt, step["expected_text"], got, probs)
            last = r if r.get("ok") else last


def extra_checks(t, rep):
    fleet = json.load(open(ROOT / "data" / "shift_fleet.json", encoding="utf-8")); fleet["served"] = {}
    bd = json.load(open(ROOT / "data" / "shift_breakdown.json", encoding="utf-8"))
    # ошибка ввода
    bad = copy.deepcopy(fleet)
    bad["points"].append({"id": "A", "fill_pct": 120, "mass_kg": 0, "time_min": -5})
    r = t.call("validate", shift=bad); r2 = t.call("plan", shift=bad)
    fields = sorted({e["field"] for e in r.get("errors", [])})
    want = ["points[4] (A).fill_pct", "points[4] (A).id", "points[4] (A).mass_kg", "points[4] (A).time_min"]
    rep.check("Ошибка ввода: повтор ID, заполнение 120%, масса 0, время −5",
              "точка A повторно: fill 120, mass 0, time −5", "ok=false, 4 ошибки с указанием полей; plan() тоже отказывает",
              describe(r), conform(r, ERROR) + conform(r2, ERROR) + ([] if fields == want and not r["ok"] and not r2["ok"]
                                                                       else [f"поля ошибок {fields}"]))
    # restore на поломке
    prev = t.call("plan", shift=fleet)
    r = t.call("restore", shift=bd, previous_plan=prev)
    probs = conform(r, RESTORE)
    got = "—"
    if not probs:
        pv = {v["vehicle"]: v for v in r["points"][0]["vehicles"]}
        got = (f"точка {r['points'][0]['id']}: V2 только время +{pv['V2']['time_only']['add_time_min']} мин; "
               f"V1 только время {pv['V1']['time_only']}, только масса {pv['V1']['mass_only']}; V1 фронт "
               + ", ".join(f"(+{o['add_mass_kg']} кг, +{o['add_time_min']} мин)" for o in pv["V1"]["pareto"]))
        if r["points"][0]["id"] != "B" or pv["V2"]["time_only"]["add_time_min"] != 10 or pv["V2"]["mass_only"] is not None \
                or pv["V1"]["time_only"] is not None or pv["V1"]["mass_only"] is not None \
                or [(o["add_mass_kg"], o["add_time_min"]) for o in pv["V1"]["pareto"]] != [(20, 15), (25, 10)]:
            probs.append("значения не совпали")
    rep.check("restore: поломка (A у V1 выполнен, V2 → 25 мин)", "shift_breakdown.json + прошлый план",
              "B; V2: +10 мин; V1: только время/масса — невозможно; фронт (+20 кг, +15 мин), (+25 кг, +10 мин)", got, probs)
    # риск
    r = t.call("risk", shift=fleet, plan=prev)
    probs = conform(r, RISK)
    if not probs and not 0.11 <= r["p_all_ok"] <= 0.15:
        probs.append(f"вероятность {r['p_all_ok']} вне ожидаемого 0,11–0,15")
    rep.check("risk: контрольная смена, оптимальный план", "V1: A; V2: B+C; разброс времени 15%, массы ±10%",
              "P(уложиться) ≈ 13% (масса у обеих машин ровно на лимите)",
              f"P = {r.get('p_all_ok', 0):.3f}, слабое место {r.get('weakest')}", probs)
    # крупная смена → запасная модель
    from bigshift import gen_big
    big = gen_big(random.Random(2026), 200, 12)
    t0 = time.perf_counter(); r = t.call("plan", shift=big); dt = time.perf_counter() - t0
    probs = plan_contract(r) if r.get("ok") else ["ok=false"]
    if not probs and r["model"] == "exact":
        probs.append("для 200 точек ожидалась запасная модель")
    if dt > 3.0:
        probs.append(f"слишком долго: {dt:.1f} с")
    rep.check("Крупная смена: 200 точек, 12 машин", "gen_big(seed 2026)",
              "model = nn_v2 (или heuristic без torch), лимиты соблюдены, ответ по контракту, ≤ ~1 с после прогрева",
              (describe(r)[-120:] if r.get("ok") else describe(r)) + f"; полный вызов {dt:.2f} с", probs)


def stateful(t, rep):
    """Для --stateful: POST /shifts/{id}/plan — при ошибке ввода 422 и последний корректный план."""
    fleet = json.load(open(ROOT / "data" / "shift_fleet.json", encoding="utf-8")); fleet["served"] = {}
    sid = f"smoke-{int(time.time())}"
    ok = t.post(f"/shifts/{sid}/plan", {"shift": fleet})
    bad = copy.deepcopy(fleet); bad["vehicles"][0]["mass_kg"] = -1
    r = t.post(f"/shifts/{sid}/plan", {"shift": bad})
    probs = []
    if not ok.get("ok"):
        probs.append("первый (корректный) расчёт не прошёл")
    if r.get("ok") is not False or "last_valid_plan" not in r:
        probs.append("ожидался ok=false и last_valid_plan")
    elif r["last_valid_plan"]["selected"] != ok["selected"]:
        probs.append("last_valid_plan не совпадает с последним корректным")
    rep.check("Backend: хранение последнего корректного плана", "корректная смена → затем лимит V1 = −1",
              "второй ответ: ok=false, ошибка поля vehicles[0] (V1).mass_kg, last_valid_plan = первый план",
              f"ошибки {r.get('errors')}; last_valid_plan {r.get('last_valid_plan', {}).get('selected')}", probs)


def main():
    t = Http(sys.argv[sys.argv.index("--url") + 1]) if "--url" in sys.argv else Local()
    if isinstance(t, Local):
        print("прогрев нейросети:", t.api.warmup())
    print(f"Смоук-тест связки {t.name}")
    rep = Report()
    control_runs(t, rep)
    extra_checks(t, rep)
    if "--stateful" in sys.argv:
        stateful(t, rep)
    print(f"\nИтог: {rep.ok}/{rep.n} проверок пройдено")
    return 0 if rep.ok == rep.n else 1


if __name__ == "__main__":
    sys.exit(main())

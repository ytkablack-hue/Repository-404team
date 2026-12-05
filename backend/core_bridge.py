"""Wire adaptation only; all planning/recovery/risk algorithms belong to core/api.py."""
from contextvars import ContextVar
from importlib import import_module

# Метод расчёта, выбранный в интерфейсе (auto | exact | nn | heuristic); задаётся на время одного расчёта.
SOLVER = ContextVar("greenpulse_solver", default="auto")


def core():
    return import_module("backend.vendor.greentech.core.api")


def core_shift(shift):
    actual={v.point_id:v for v in shift.completed}
    return dict(urgent_threshold_pct=85,
        points=[dict(id=p.id,name=p.name,material=p.material,
                     fill_pct=actual[p.id].fill if p.id in actual else p.fill,
                     mass_kg=actual[p.id].mass if p.id in actual else p.mass,
                     time_min=actual[p.id].time if p.id in actual else p.time) for p in shift.points],
        vehicles=[dict(id=t.id,
            mass_kg=t.mass_limit if t.available else 0,
            time_min=t.time_limit if t.available else 0)
            for t in shift.trucks],
        served={t.id:[v.point_id for v in shift.completed if v.truck_id==t.id] for t in shift.trucks})


def checked(result):
    if not result.get("ok"):
        raise ValueError("; ".join(f"{e['field']}: {e['message']}" for e in result.get("errors",[])))
    return result


def plan(shift, previous=None):
    return checked(core().plan(core_shift(shift),previous,solver=SOLVER.get()))


def assignments(result):
    return {v["id"]:list(v["added"]) for v in result["vehicles"]}

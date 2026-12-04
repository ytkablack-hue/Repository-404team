"""Proposed optimizer contract: solve(shift_dict) -> {truck_id: [point_id]}.

The production implementation must be supplied by participant 1 in optimizer.py.
"""
from importlib import import_module
from fractions import Fraction

from .models import Shift


class OptimizerUnavailable(Exception):
    pass


def team_solver(shift: Shift):
    try:
        module = import_module("optimizer")
    except ModuleNotFoundError as exc:
        if exc.name != "optimizer":
            raise
        raise OptimizerUnavailable("optimizer.py from participant 1 is not integrated") from exc
    return module.solve(shift.model_dump())


def make_plan(shift: Shift, solver=team_solver):
    assignments = solver(shift.model_copy(deep=True))
    points = {p.id: p for p in shift.points}
    done = {v.point_id for v in shift.completed}
    if not isinstance(assignments, dict) or set(assignments) != {t.id for t in shift.trucks}:
        raise ValueError("optimizer: must return one list per truck ID")
    seen = set(done)
    rows = []
    for truck in shift.trucks:
        ids = assignments[truck.id]
        if not isinstance(ids, list):
            raise ValueError(f"optimizer: {truck.id} must contain a list")
        for point_id in ids:
            if not isinstance(point_id, str) or point_id not in points or point_id in seen:
                raise ValueError(f"optimizer: duplicate/completed/unknown point {point_id}")
            seen.add(point_id)
        history = [v for v in shift.completed if v.truck_id == truck.id]
        actual_mass = sum(Fraction(str(v.mass)) for v in history)
        actual_time = sum(Fraction(str(v.time)) for v in history)
        mass = actual_mass + sum(Fraction(str(points[p].mass)) for p in ids)
        time = actual_time + sum(Fraction(str(points[p].time)) for p in ids)
        mass_limit, time_limit = Fraction(str(truck.mass_limit)), Fraction(str(truck.time_limit))
        if ids and (mass > mass_limit or time > time_limit):
            raise ValueError(f"optimizer: new assignment exceeds {truck.id} limits")
        rows.append(dict(truck_id=truck.id, planned=ids,
                         completed=[v.model_dump() for v in history],
                         actual_mass=actual_mass, actual_time=actual_time,
                         mass=mass, time=time,
                         remaining_mass=max(0, mass_limit-mass),
                         remaining_time=max(0, time_limit-time),
                         excess_mass=max(0, actual_mass-mass_limit),
                         excess_time=max(0, actual_time-time_limit)))
    deferred = []
    for point in shift.points:
        if point.id in seen:
            continue
        reasons = {}
        for truck, row in zip(shift.trucks, rows):
            reasons[truck.id] = [name for name, exceeded in (
                ("mass", row["mass"] + Fraction(str(point.mass)) > Fraction(str(truck.mass_limit))),
                ("time", row["time"] + Fraction(str(point.time)) > Fraction(str(truck.time_limit)))) if exceeded]
        deferred.append(dict(point_id=point.id, urgent=point.fill >= 85,
                             reasons=reasons, scope="addition_to_current_plan"))
    total_mass, total_time = sum(r["mass"] for r in rows), sum(r["time"] for r in rows)
    for row in rows:
        for field in ("actual_mass", "actual_time", "mass", "time", "remaining_mass", "remaining_time", "excess_mass", "excess_time"):
            row[field] = float(row[field])
    return dict(trucks=rows, deferred=deferred, inputs=shift.model_dump(),
                urgent=sum(v.fill >= 85 for v in shift.completed) +
                       sum(points[p].fill >= 85 for row in rows for p in row["planned"]),
                mass=float(total_mass), time=float(total_time),
                explanation="No new visits planned; see per-truck deferred reasons" if not any(r["planned"] for r in rows)
                else "Urgent count, mass, then minimum time; completed visits retained")

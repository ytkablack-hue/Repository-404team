"""Proposed optimizer contract: solve(shift_dict) -> {truck_id: [point_id]}.

The production implementation must be supplied by participant 1 in optimizer.py.
"""
from importlib import import_module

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
    assignments = solver(shift)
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
        actual_mass = sum(v.mass for v in history)
        actual_time = sum(v.time for v in history)
        mass = actual_mass + sum(points[p].mass for p in ids)
        time = actual_time + sum(points[p].time for p in ids)
        if ids and (mass > truck.mass_limit or time > truck.time_limit):
            raise ValueError(f"optimizer: new assignment exceeds {truck.id} limits")
        rows.append(dict(truck_id=truck.id, planned=ids,
                         completed=[v.model_dump() for v in history],
                         actual_mass=actual_mass, actual_time=actual_time,
                         mass=mass, time=time,
                         remaining_mass=max(0, truck.mass_limit-mass),
                         remaining_time=max(0, truck.time_limit-time),
                         excess_mass=max(0, actual_mass-truck.mass_limit),
                         excess_time=max(0, actual_time-truck.time_limit)))
    deferred = []
    for point in shift.points:
        if point.id in seen:
            continue
        reasons = {}
        for truck, row in zip(shift.trucks, rows):
            reasons[truck.id] = [name for name, exceeded in (
                ("mass", row["mass"] + point.mass > truck.mass_limit),
                ("time", row["time"] + point.time > truck.time_limit)) if exceeded]
        deferred.append(dict(point_id=point.id, urgent=point.fill >= 85,
                             reasons=reasons, scope="addition_to_current_plan"))
    return dict(trucks=rows, deferred=deferred, inputs=shift.model_dump(),
                urgent=sum(v.fill >= 85 for v in shift.completed) +
                       sum(points[p].fill >= 85 for row in rows for p in row["planned"]),
                mass=sum(row["mass"] for row in rows), time=sum(row["time"] for row in rows),
                explanation="No new feasible visits" if not any(r["planned"] for r in rows)
                else "Urgent count, mass, then minimum time; completed visits retained")

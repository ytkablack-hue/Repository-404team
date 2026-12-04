"""Exact minimum single-constraint changes; the team kernel builds the forecast.

This optional recovery feature does not modify the saved shift or the core solver.
"""
from fractions import Fraction
from itertools import product
from math import isfinite, nextafter, inf

from .models import MAX_FREE_POINTS, Shift
from .planning import make_plan, team_solver


def recovery(shift: Shift, current: dict, solver=team_solver):
    done = {v.point_id for v in shift.completed}
    free = [p for p in shift.points if p.id not in done]
    if len(free)>MAX_FREE_POINTS:
        raise ValueError(f"points: recovery supports at most {MAX_FREE_POINTS} uncompleted points")
    deferred = [p["point_id"] for p in current["deferred"] if p["urgent"]]
    result = dict(version=shift.version, current_urgent=current["urgent"], deferred_urgent=deferred,
                  recommendations={"time_limit": [], "mass_limit": []},
                  scope="minimum increase of one constraint; all other limits and completed snapshots fixed")
    if not deferred:
        return result
    fleet = shift.trucks
    limits = [[Fraction(str(t.mass_limit)), Fraction(str(t.time_limit))] for t in fleet]
    history = [[sum(Fraction(str(getattr(v, field))) for v in shift.completed if v.truck_id == t.id)
                for field in ("mass", "time")] for t in fleet]
    weights = [(Fraction(str(p.mass)), Fraction(str(p.time))) for p in free]
    done_urgent = sum(v.fill >= 85 for v in shift.completed)
    minimum = {}
    # ponytail: exact recovery enumerates <=3^8 assignments; input cap is enforced
    # by Shift, so no background job or approximate/binary-search minimum is needed.
    for choices in product(range(len(fleet)+1), repeat=len(free)):
        urgent = done_urgent + sum(p.fill >= 85 for p, c in zip(free, choices) if c)
        if urgent <= current["urgent"]:
            continue
        costs = [row.copy() for row in history]
        assigned = [False]*len(fleet)
        for i, choice in enumerate(choices):
            if choice:
                assigned[choice-1] = True
                costs[choice-1][0] += weights[i][0]
                costs[choice-1][1] += weights[i][1]
        for truck in range(len(fleet)):
            if any(assigned[k] and k != truck and any(costs[k][d] > limits[k][d] for d in (0, 1))
                   for k in range(len(fleet))):
                continue
            for dimension in (0, 1):
                if assigned[truck] and costs[truck][1-dimension] > limits[truck][1-dimension]:
                    continue
                boundary = costs[truck][dimension]
                if boundary > limits[truck][dimension]:
                    key = truck, dimension
                    if key not in minimum or boundary < minimum[key]:
                        minimum[key] = boundary
    for (truck, dimension), boundary in sorted(minimum.items()):
        new_limit = float(boundary)
        while isfinite(new_limit) and Fraction(str(new_limit)) < boundary:
            new_limit = nextafter(new_limit, inf)
        if not isfinite(new_limit):
            continue
        field, unit = ("mass_limit", "кг") if dimension == 0 else ("time_limit", "мин")
        changed = shift.model_copy(deep=True)
        setattr(changed.trucks[truck], field, new_limit)
        plan = make_plan(changed, solver)
        if plan["urgent"] <= current["urgent"]:
            raise ValueError("Recovery boundary did not restore an additional urgent visit")
        increase = Fraction(str(new_limit))-limits[truck][dimension]
        result["recommendations"][field].append(dict(truck_id=fleet[truck].id, dimension=field,
            increase=float(increase), increase_exact=str(increase), new_limit=new_limit,
            unit=unit, plan=plan))
    return result

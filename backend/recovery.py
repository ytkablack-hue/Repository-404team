"""Legacy wire-shape adaptation of the supplied core.restore; no second search."""
from fractions import Fraction
from .core_bridge import core, core_shift, checked
from .planning import make_plan, team_solver

# Exact restore performs many searches. Keep interactive restoration to official-size sets.
MAX_INTERACTIVE_RESTORE = 8

def recovery(shift, current, solver=team_solver):
    done={v.point_id for v in shift.completed}
    if sum(p.id not in done for p in shift.points)>MAX_INTERACTIVE_RESTORE:
        raise ValueError("points: interactive restore supports at most 8 uncompleted points; large-shift planning remains available")
    source=checked(core().restore(core_shift(shift)))
    result=dict(version=shift.version,current_urgent=current["urgent"],
        deferred_urgent=[p["point_id"] for p in current["deferred"] if p["urgent"]],
        recommendations={"time_limit":[],"mass_limit":[]},
        scope="core.restore: minimum per target/truck/constraint; other limits and completed snapshots fixed",
        restore=source)
    candidates={}
    for point in source["points"]:
        for vehicle in point["vehicles"]:
            truck=next(t for t in shift.trucks if t.id==vehicle["vehicle"])
            if not truck.available:continue
            for key,field,unit in (("time_only","time_limit","мин"),("mass_only","mass_limit","кг")):
                option=vehicle[key]
                if not option or option["plan"]["urgent"]<=current["urgent"]:continue
                limit=option["new_limits"]["time_min" if field=="time_limit" else "mass_kg"]
                if limit<=getattr(truck,field):continue
                pair=(truck.id,field)
                if pair not in candidates or limit<candidates[pair][0]:candidates[pair]=(limit,unit)
    for (truck_id,field),(limit,unit) in candidates.items():
        changed=shift.model_copy(deep=True);truck=next(t for t in changed.trucks if t.id==truck_id)
        increase=Fraction(str(limit))-Fraction(str(getattr(truck,field)));setattr(truck,field,limit)
        forecast=make_plan(changed,solver)
        result["recommendations"][field].append(dict(truck_id=truck_id,dimension=field,increase=float(increase),
            increase_exact=str(increase),new_limit=limit,unit=unit,plan=forecast))
    return result

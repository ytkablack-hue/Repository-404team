"""Exact joint optimizer for independent depot-return collection trips."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable


@dataclass(frozen=True)
class Point:
    id: str
    name: str
    material: str
    fill_percent: float
    mass_kg: float
    trip_minutes: float
    urgent: bool | None = None

    @property
    def is_urgent(self) -> bool:
        return self.fill_percent >= 85


@dataclass(frozen=True)
class Vehicle:
    id: str
    max_mass_kg: float
    max_minutes: float
    available: bool = True


@dataclass
class Plan:
    assignments: dict[str, list[str]]
    urgent_served: list[str]
    total_mass_kg: float
    vehicle_minutes: dict[str, float]
    remaining_limits: dict[str, dict[str, float]]
    deferred: list[str]
    rejection_reasons: dict[str, list[str]]
    objective: dict[str, float | int]

    @property
    def score(self) -> tuple[int, float, float]:
        return (int(self.objective["urgent_count"]), float(self.objective["total_mass_kg"]), -float(self.objective["total_minutes"]))


def optimize(points: Iterable[Point], vehicles: Iterable[Vehicle], *, fixed_assignments: dict[str, str] | None = None) -> Plan:
    pts, fleet = list(points), list(vehicles)
    if len(fleet) != 2:
        raise ValueError("Exactly two vehicles are required")
    if len({p.id for p in pts}) != len(pts):
        raise ValueError("Point IDs must be unique")
    if any(p.mass_kg < 0 or p.trip_minutes < 0 or not 0 <= p.fill_percent <= 100 for p in pts):
        raise ValueError("Invalid point values")
    if any(v.max_mass_kg < 0 or v.max_minutes < 0 for v in fleet):
        raise ValueError("Vehicle limits cannot be negative")
    by_id = {p.id: p for p in pts}
    fixed = fixed_assignments or {}
    if any(pid not in by_id for pid in fixed):
        raise ValueError("Unknown fixed point")
    ids = [v.id for v in fleet]
    if any(vid not in ids for vid in fixed.values()):
        raise ValueError("Unknown fixed vehicle")
    best_key = None
    best_choices = None
    # Choices: deferred, vehicle 1, vehicle 2. Fixed completed work is preloaded.
    free = [p for p in pts if p.id not in fixed]
    for choices in product(range(3), repeat=len(free)):
        selected = {vid: [] for vid in ids}
        for pid, vid in fixed.items():
            selected[vid].append(pid)
        for point, choice in zip(free, choices):
            if choice:
                selected[ids[choice - 1]].append(point.id)
        mass = {vid: sum(by_id[i].mass_kg for i in selected[vid]) for vid in ids}
        mins = {vid: sum(by_id[i].trip_minutes for i in selected[vid]) for vid in ids}
        if any(not v.available and selected[v.id] for v in fleet):
            continue
        if any(mass[v.id] > v.max_mass_kg or mins[v.id] > v.max_minutes for v in fleet):
            continue
        urgent = sum(by_id[i].is_urgent for ids_ in selected.values() for i in ids_)
        total_mass, total_minutes = sum(mass.values()), sum(mins.values())
        key = (urgent, total_mass, -total_minutes)
        if best_key is None or key > best_key:
            best_key, best_choices = key, selected
    if best_choices is None:
        raise ValueError("No feasible plan for fixed assignments")
    assigned = {p for group in best_choices.values() for p in group}
    deferred = [p.id for p in pts if p.id not in assigned]
    mass = {v.id: sum(by_id[i].mass_kg for i in best_choices[v.id]) for v in fleet}
    mins = {v.id: sum(by_id[i].trip_minutes for i in best_choices[v.id]) for v in fleet}
    reasons: dict[str, list[str]] = {}
    for pid in deferred:
        p = by_id[pid]
        limits = []
        for v in fleet:
            if not v.available:
                limits.append(f"{v.id}: vehicle unavailable")
                continue
            if mass[v.id] + p.mass_kg > v.max_mass_kg:
                limits.append(f"{v.id}: mass shortfall {mass[v.id] + p.mass_kg - v.max_mass_kg:g} kg")
            if mins[v.id] + p.trip_minutes > v.max_minutes:
                limits.append(f"{v.id}: time shortfall {mins[v.id] + p.trip_minutes - v.max_minutes:g} min")
        reasons[pid] = limits or ["Omitting this point preserves the lexicographically better fleet-wide plan"]
    urgent_ids = [i for group in best_choices.values() for i in group if by_id[i].is_urgent]
    by_vehicle = {v.id: v for v in fleet}
    return Plan(best_choices, urgent_ids, sum(mass.values()), mins,
                {v.id: {"mass_kg": v.max_mass_kg - mass[v.id], "minutes": v.max_minutes - mins[v.id]} for v in fleet},
                deferred, reasons, {"urgent_count": len(urgent_ids), "total_mass_kg": sum(mass.values()), "total_minutes": sum(mins.values())})


def counterfactual(points: list[Point], vehicles: list[Vehicle], point_id: str, current: Plan | None = None, fixed_assignments: dict[str,str] | None = None) -> dict:
    """Find exact minimum single-limit changes that make inclusion optimal."""
    current = current or optimize(points, vehicles)
    if point_id not in {p.id for p in points}:
        raise ValueError("Unknown point")
    if any(point_id in group for group in current.assignments.values()):
        return {"point_id": point_id, "already_included": True, "minimum_limit_increase": 0, "plan": current}
    target = next(p for p in points if p.id == point_id)
    changes = []
    for v in vehicles:
        if not v.available:
            continue
        for dimension, demand, limit in (("mass_kg", target.mass_kg, v.max_mass_kg), ("minutes", target.trip_minutes, v.max_minutes)):
            def trial(delta: float) -> Plan | None:
                changed=[Vehicle(x.id,x.max_mass_kg+(delta if x.id==v.id and dimension=="mass_kg" else 0),x.max_minutes+(delta if x.id==v.id and dimension=="minutes" else 0),x.available) for x in vehicles]
                try:
                    result=optimize(points,changed,fixed_assignments={**(fixed_assignments or {}),point_id:v.id})
                    return result if result.score >= current.score else None
                except ValueError:
                    return None
            if trial(0) is not None:
                delta, plan=0.0,trial(0)
            else:
                lo=0.0
                hi=max(1.0,sum(p.mass_kg for p in points)) if dimension=="mass_kg" else max(1.0,sum(p.trip_minutes for p in points))
                if trial(hi) is None:
                    continue
                for _ in range(60):
                    mid=(lo+hi)/2
                    if trial(mid) is None:lo=mid
                    else:hi=mid
                delta=hi;plan=trial(hi)
            changes.append({"vehicle_id":v.id,"limit":dimension,"increase":delta,"changed_plan":plan})
    if not changes:
        # A single constraint may not be enough. Enumerate all forced-target
        # allocations and report the exact paired capacity/time shortfall.
        from itertools import product as choices
        fixed=fixed_assignments or {}
        free=[p for p in points if p.id not in fixed and p.id!=point_id]
        paired=[]
        byid={p.id:p for p in points}
        for v in vehicles:
            if not v.available:continue
            for assignment in choices(range(3),repeat=len(free)):
                buckets={x.id:[pid for pid,owner in fixed.items() if owner==x.id] for x in vehicles}
                buckets[v.id].append(point_id)
                for p,choice in zip(free,assignment):
                    if choice:buckets[vehicles[choice-1].id].append(p.id)
                masses={x.id:sum(byid[i].mass_kg for i in buckets[x.id]) for x in vehicles}
                times={x.id:sum(byid[i].trip_minutes for i in buckets[x.id]) for x in vehicles}
                if any(not x.available and buckets[x.id] for x in vehicles):continue
                if any(x.id!=v.id and (masses[x.id]>x.max_mass_kg or times[x.id]>x.max_minutes) for x in vehicles):continue
                urgent=sum(byid[i].is_urgent for group in buckets.values() for i in group)
                mass=sum(masses.values());minutes=sum(times.values());score=(urgent,mass,-minutes)
                if score<current.score:continue
                kg=max(0,masses[v.id]-v.max_mass_kg);mins=max(0,times[v.id]-v.max_minutes)
                pair={"vehicle_id":v.id,"mass_kg":kg,"minutes":mins}
                if pair not in paired:paired.append(pair)
        paired=[x for x in paired if not any(y["vehicle_id"]==x["vehicle_id"] and y["mass_kg"]<=x["mass_kg"] and y["minutes"]<=x["minutes"] and (y["mass_kg"]<x["mass_kg"] or y["minutes"]<x["minutes"]) for y in paired)]
        if not paired:return {"point_id":point_id,"already_included":False,"possible":False,"reason":"No feasible single or paired limit change can include this point"}
        paired.sort(key=lambda x:(x["mass_kg"]+x["minutes"],x["vehicle_id"]))
        return {"point_id":point_id,"already_included":False,"possible":True,"minimum_changes":changes,"paired_changes":paired}
    changes.sort(key=lambda item:(item["increase"],item["limit"],item["vehicle_id"]))
    return {"point_id":point_id,"already_included":False,"possible":True,"minimum_changes":changes}

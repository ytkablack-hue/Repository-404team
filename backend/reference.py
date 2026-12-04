"""Independent exhaustive QA oracle; never imports the team's optimizer.

Run: python -m backend.reference data/official.json
Intended for small verification datasets, not the production API.
"""
import itertools
import json
import sys
from fractions import Fraction

from .models import Shift


def reference(shift: Shift) -> dict[str, list[str]]:
    done = {v.point_id for v in shift.completed}
    points = sorted((p for p in shift.points if p.id not in done), key=lambda p: p.id)
    # ponytail: exponential QA oracle; keep verification inputs small (<= 10).
    if len(points) > 10:
        raise ValueError("reference supports at most 10 free points")
    weights = {p.id: Fraction(str(p.mass)) for p in points}
    minutes = {p.id: Fraction(str(p.time)) for p in points}
    best_key, best = None, None
    for choices in itertools.product(range(len(shift.trucks) + 1), repeat=len(points)):
        selected = [p for p, choice in zip(points, choices) if choice]
        valid = True
        for number, truck in enumerate(shift.trucks, 1):
            history = [v for v in shift.completed if v.truck_id == truck.id]
            assigned = [p for p, choice in zip(points, choices) if choice == number]
            mass = sum(Fraction(str(v.mass)) for v in history)
            time = sum(Fraction(str(v.time)) for v in history)
            if assigned and (not truck.available or mass + sum(weights[p.id] for p in assigned) > Fraction(str(truck.mass_limit))
                             or time + sum(minutes[p.id] for p in assigned) > Fraction(str(truck.time_limit))):
                valid = False
                break
        if not valid:
            continue
        key = (-sum(p.fill >= 85 for p in selected), -sum(weights[p.id] for p in selected),
               sum(minutes[p.id] for p in selected), tuple(p.id for p in selected))
        if best_key is None or key < best_key:
            best_key = key
            best = {t.id: [p.id for p, choice in zip(points, choices) if choice == i]
                    for i, t in enumerate(shift.trucks, 1)}
    return best


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        print(json.dumps(reference(Shift.model_validate(json.load(source))), ensure_ascii=False))

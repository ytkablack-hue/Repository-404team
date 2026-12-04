"""QA baselines, independent expectations, and real C comparison.

--prepare saves 12 inputs + independent reference outputs without claiming C ran.
Without --prepare, optimizer.py must exist. Times are perf_counter_ns milliseconds.
"""
import argparse
import csv
import json
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns
from fractions import Fraction

from .api import initial
from .models import CompletedVisit, Shift
from .planning import make_plan, team_solver
from .reference import reference

ROOT = Path(__file__).resolve().parents[1]


def baseline(shift, mode, single_solver=reference):
    if mode == "B":
        assignments = {t.id: [] for t in shift.trucks}
        remaining = shift.model_copy(deep=True)
        for truck in reversed(shift.trucks):
            single = Shift(points=remaining.points, trucks=[truck], completed=[
                v for v in shift.completed if v.truck_id == truck.id])
            # Histories belonging to other trucks exclude those points too.
            used = {v.point_id for v in shift.completed}
            single.points = [p for p in single.points if p.id not in used or
                             any(v.point_id == p.id for v in single.completed)]
            ids = single_solver(single)[truck.id]
            assignments[truck.id] = ids
            remaining.points = [p for p in remaining.points if p.id not in ids]
        return assignments
    assignments = {t.id: [] for t in shift.trucks}
    mass = {t.id: sum(Fraction(str(v.mass)) for v in shift.completed if v.truck_id == t.id) for t in shift.trucks}
    time = {t.id: sum(Fraction(str(v.time)) for v in shift.completed if v.truck_id == t.id) for t in shift.trucks}
    for point in sorted(shift.points, key=lambda p: p.id):
        if any(v.point_id == point.id for v in shift.completed):
            continue
        for truck in shift.trucks:
            weight, minutes = Fraction(str(point.mass)), Fraction(str(point.time))
            if truck.available and mass[truck.id]+weight <= Fraction(str(truck.mass_limit)) and time[truck.id]+minutes <= Fraction(str(truck.time_limit)):
                assignments[truck.id].append(point.id)
                mass[truck.id] += weight
                time[truck.id] += minutes
                break
    return assignments


def scenarios(initial_solver=reference):
    sources = json.loads((ROOT / "data/experiment_sets.json").read_text(encoding="utf-8"))
    for source in sources:
        shift = Shift.model_validate(source["shift"])
        optimal = initial_solver(shift.model_copy(deep=True))
        make_plan(shift, lambda _: optimal)
        first_visit = next(((truck, optimal[truck.id][0]) for truck in shift.trucks
                            if optimal[truck.id]), None)
        if first_visit is None:
            raise ValueError(f"{source['name']}: initial solver returned no visit to complete")
        truck, point_id = first_visit
        first = truck, next(p for p in shift.points if p.id == point_id)
        for state in ("initial", "time_minus_5", "completed_time_minus_5"):
            current = shift.model_copy(deep=True)
            if state != "initial":
                current.trucks[1].time_limit -= 5
            if state == "completed_time_minus_5":
                truck, point = first
                current.completed.append(CompletedVisit(point_id=point.id, truck_id=truck.id,
                    mass=point.mass, time=point.time, fill=point.fill, sequence=1))
            yield f"{source['name']}/{state}", current


def metrics(plan):
    return [plan["urgent"], plan["mass"], plan["time"]]


def exact_metrics(shift, assignments):
    """Compare objectives before JSON float rounding can hide a difference."""
    selected = {pid for route in assignments.values() for pid in route}
    visits = [*shift.completed, *(p for p in shift.points if p.id in selected)]
    return [sum(v.fill >= 85 for v in visits),
            str(sum(Fraction(str(v.mass)) for v in visits)),
            str(sum(Fraction(str(v.time)) for v in visits))]


def controls(prepare):
    report = {"status": "reference_preparation" if prepare else "measured_with_team_C",
              "single": [], "sequential_loss": {}}
    for limit in (45, 50):
        shift = initial()
        shift.trucks[0].mass_limit = limit
        plans = {"A": make_plan(shift, lambda s: baseline(s, "A")),
                 "reference": make_plan(shift, reference)}
        if not prepare:
            plans["C"] = make_plan(shift, team_solver)
        report["single"].append({"shift": shift.model_dump(), "plans": plans})
    shift = next(s for n, s in scenarios() if n == "exact_sequential_loss/initial")
    plans = {"B": make_plan(shift, lambda s: baseline(s, "B", reference if prepare else team_solver)),
             "reference": make_plan(shift, reference)}
    if not prepare:
        plans["C"] = make_plan(shift, team_solver)
    report["sequential_loss"] = {"shift": shift.model_dump(), "plans": plans,
        "explanation": "B assigns A+B to M2, leaving C for M1 (15 kg). "
                       "The independent optimum assigns B to M1 and C+D to M2 (16 kg). "
                       "Both serve three urgent points; the difference is 1 kg."}
    return report


def run(prepare=False, output=None):
    output = Path(output or ROOT / "docs/backend/experiment")
    output.mkdir(parents=True, exist_ok=True)
    inputs, expected, rows = [], [], []
    for name, shift in scenarios(reference if prepare else team_solver):
        truth = make_plan(shift, reference)
        expected_exact = exact_metrics(shift, reference(shift))
        inputs.append(dict(scenario=name, shift=shift.model_dump()))
        expected.append(dict(scenario=name, assignments=reference(shift), metrics=metrics(truth), exact_metrics=expected_exact))
        if prepare:
            continue
        for mode in "ABC":
            solver = team_solver if mode == "C" else lambda s, m=mode: baseline(s, m, team_solver)
            start = perf_counter_ns()
            assignments = None
            elapsed = None
            try:
                assignments = solver(shift.model_copy(deep=True))
                elapsed = (perf_counter_ns()-start)/1_000_000
                plan = make_plan(shift, lambda _: assignments)
                actual = metrics(plan)
                actual_exact = exact_metrics(shift, assignments)
                violation, detail = 0, ""
            except Exception as exc:
                if elapsed is None:
                    elapsed = (perf_counter_ns()-start)/1_000_000
                plan, actual, actual_exact = None, None, None
                violation, detail = int(assignments is not None), f"{type(exc).__name__}: {exc}"
            rows.append(dict(scenario=name, mode=mode, expected=metrics(truth), actual=actual,
                             expected_exact=expected_exact, actual_exact=actual_exact,
                             optimal=actual_exact == expected_exact, violations=violation, errors=int(bool(detail)),
                             elapsed_ms=elapsed, assignments=assignments, error=detail,
                             actual_excess=[] if plan is None else [
                                 [r["truck_id"], r["excess_mass"], r["excess_time"]] for r in plan["trucks"]]))
    for filename, content in (("inputs.json", inputs), ("reference.json", expected)):
        (output / filename).write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    control_report = controls(prepare)
    filename = "controls-reference.json" if prepare else "controls-results.json"
    (output / filename).write_text(json.dumps(control_report, ensure_ascii=False, indent=2), encoding="utf-8")
    if not prepare:
        (output / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        with (output / "results.csv").open("w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        summary = {m: dict(optimal=sum(r["optimal"] for r in rows if r["mode"] == m),
                           violations=sum(r["violations"] for r in rows if r["mode"] == m),
                           errors=sum(r["errors"] for r in rows if r["mode"] == m)) for m in "ABC"}
        (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        source_paths = ["backend/vendor/greentech/core/api.py", "backend/vendor/greentech/core/optimizer.py", "backend/planning.py", "backend/experiment.py",
                        "backend/reference.py", "data/experiment_sets.json"]
        provenance = dict(run_utc=datetime.now(timezone.utc).isoformat(), python=sys.version,
                          kernel="core.api.plan", kernel_source_commit="acf5c4cd9c7a625164b213652a4759f0d40bc19c",
                          timing="perf_counter_ns around solver call; elapsed_ms in milliseconds",
                          A="ID order, first fitting truck", B="team kernel for second truck then first", C="joint team kernel",
                          sha256={path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest() for path in source_paths})
        (output / "provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    return inputs, expected, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    inputs, expected, rows = run(args.prepare)
    print(f"{len(inputs)} inputs, {len(expected)} independent references, {len(rows)} actual A/B/C rows")

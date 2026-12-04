"""Reproducible kernel scaling benchmark; no application database is used."""
import json
from fractions import Fraction
from pathlib import Path
from statistics import median
from time import perf_counter

from .api import initial
from .greenpulse.optimizer import Point, optimize_fleet
from .models import Point as InputPoint
from .planning import make_plan
from .recovery import recovery


def run():
    rows=[]
    for mode in ("single","fleet"):
        for count in (4,6,8,9,10):
            pts=[Point(str(i),Fraction(2+i%3),Fraction(2+i%4),Fraction(90),True) for i in range(count)]
            fleet=[(Fraction(8),Fraction(10))]+([(Fraction(10),Fraction(12))] if mode=="fleet" else [])
            samples=[]
            for _ in range(3 if count<=8 else 1):
                start=perf_counter(); optimize_fleet(pts,fleet);samples.append((perf_counter()-start)*1000)
            row=dict(mode=mode,free_points=count,samples_ms=samples,median_ms=median(samples),assignments=3**count)
            rows.append(row)
            print(f"{mode} n={count}: {row['median_ms']:.2f} ms",flush=True)
    shift=initial("fleet")
    shift.points=[InputPoint(id=str(i),name=str(i),material="paper",fill=90,
                             mass=3 if i<4 else 1,time=1 if i<4 else 3) for i in range(8)]
    for truck in shift.trucks:
        truck.mass_limit=4;truck.time_limit=4
    current=make_plan(shift)
    samples=[]
    for _ in range(3):
        start=perf_counter();forecast=recovery(shift,current);samples.append((perf_counter()-start)*1000)
    result=dict(method="perf_counter wall time, milliseconds; raw exact kernel: 3 repetitions through 8 points, 1 for 9/10; recovery via core API",
                kernel_rows=rows,recovery_eight_points_ms=samples,recovery_median_ms=median(samples),
                recovery_recommendation_count=sum(len(v) for v in forecast['recommendations'].values()),
                application_limit_free_points=200, interactive_restore_limit=8,
                reason="Core selects exact up to 40 free points/300ms, then nn_v2 or heuristic; interactive restore is limited to 8. Measurements are examples, not worst-case guarantees.")
    destination=Path(__file__).resolve().parents[1]/"docs/backend/PERFORMANCE.json"
    destination.write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result


if __name__=="__main__":
    run()

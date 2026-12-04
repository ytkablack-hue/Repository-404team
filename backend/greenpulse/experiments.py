"""Deterministic algorithm comparison and independent exhaustive oracle."""
from itertools import product
from .optimizer import Point, Vehicle, optimize

def reference(points, vehicles, fixed=None):
    best = None
    winner = None
    fixed=fixed or {}
    free=[p for p in points if p.id not in fixed]
    for choice in product(range(3), repeat=len(free)):
        buckets = {v.id: [] for v in vehicles}
        for p in points:
            if p.id in fixed:buckets[fixed[p.id]].append(p)
        for p, c in zip(free, choice):
            if c: buckets[vehicles[c-1].id].append(p)
        if any(sum(p.mass_kg for p in buckets[v.id]) > v.max_mass_kg or sum(p.trip_minutes for p in buckets[v.id]) > v.max_minutes or (not v.available and buckets[v.id]) for v in vehicles): continue
        key = (sum(p.is_urgent for xs in buckets.values() for p in xs), sum(p.mass_kg for xs in buckets.values() for p in xs), -sum(p.trip_minutes for xs in buckets.values() for p in xs))
        if best is None or key > best: best, winner = key, buckets
    return best, winner

def scenarios():
    cases = [
      [("A","paper",90,10,10),("B","plastic",90,7,7),("C","glass",88,4,4),("D","paper",91,5,5),("E","plastic",40,50,50)],
      [("A","glass",92,22,17),("B","paper",86,14,12),("C","plastic",72,9,8),("D","glass",55,16,13),("E","paper",95,11,11),("F","plastic",30,7,7)],
      [("A","paper",89,20,15),("B","glass",87,18,14),("C","plastic",45,10,10),("D","paper",91,13,9),("E","glass",61,24,18),("F","plastic",40,8,6),("G","paper",20,50,50)],
      [("A","plastic",94,16,14),("B","paper",88,24,20),("C","glass",83,19,16),("D","plastic",60,12,11),("E","paper",30,8,7),("F","glass",90,10,8),("G","plastic",35,6,5),("H","paper",50,80,60)]
    ]
    output=[]
    for ci, rows in enumerate(cases,1):
        pts=[Point(i,i,m,f,mass,t) for i,m,f,mass,t in rows]
        base=[Vehicle("V1",10,10),Vehicle("V2",10,10)] if ci==1 else [Vehicle("V1",45,50),Vehicle("V2",55,55)]
        for variant in range(3):
            fleet=[Vehicle(v.id,v.max_mass_kg,v.max_minutes-(5 if variant else 0),v.available) for v in base]
            fixed={}
            if variant==2:
                first=optimize(pts,fleet)
                for v in fleet:
                    if first.assignments[v.id]: fixed[first.assignments[v.id][0]]=v.id; break
                ps=pts
            else: ps=pts
            c=optimize(ps,fleet,fixed_assignments=fixed)
            remaining=[p for p in ps if p.id not in fixed]
            a={v.id:[pid for pid,owner in fixed.items() if owner==v.id] for v in fleet}
            am={v.id:sum(next(p.mass_kg for p in pts if p.id==pid) for pid in a[v.id]) for v in fleet}; at={v.id:sum(next(p.trip_minutes for p in pts if p.id==pid) for pid in a[v.id]) for v in fleet}
            for p in sorted(remaining,key=lambda x:x.id):
                for v in fleet:
                    if v.available and am[v.id]+p.mass_kg<=v.max_mass_kg and at[v.id]+p.trip_minutes<=v.max_minutes:
                        a[v.id].append(p.id); am[v.id]+=p.mass_kg; at[v.id]+=p.trip_minutes; break
            # Algorithm B optimizes V2, then assigns remaining feasible trips to V1.
            v2=fleet[1]; only=optimize(remaining,[v2,Vehicle("_unused",0,0,False)])
            b={v.id:[pid for pid,owner in fixed.items() if owner==v.id] for v in fleet}; b[v2.id].extend(only.assignments[v2.id]); used=set(b["V1"]+b["V2"])
            usedm=sum(next(p.mass_kg for p in pts if p.id==i) for i in b["V1"]); usedt=sum(next(p.trip_minutes for p in pts if p.id==i) for i in b["V1"])
            for p in sorted([p for p in remaining if p.id not in used],key=lambda x:x.id):
                if usedm+p.mass_kg<=fleet[0].max_mass_kg and usedt+p.trip_minutes<=fleet[0].max_minutes: b["V1"].append(p.id); usedm+=p.mass_kg; usedt+=p.trip_minutes
            oracle,_=reference(ps,fleet,fixed)
            def counts(assign):
                by={p.id:p for p in pts}; chosen=[by[i] for xs in assign.values() for i in xs]
                return {"urgent":sum(p.is_urgent for p in chosen),"mass_kg":sum(p.mass_kg for p in chosen),"minutes":sum(p.trip_minutes for p in chosen)}
            outputs={"A":counts(a),"B":counts(b),"C":counts(c.assignments)}
            assignment_map={"A":a,"B":b,"C":c.assignments}
            constraints={v.id:v for v in fleet}
            metrics={}
            for name,assign in assignment_map.items():
                flat=[pid for group in assign.values() for pid in group]
                byid={p.id:p for p in pts}
                violations=sum(sum(byid[i].mass_kg for i in assign.get(v.id,[]))>v.max_mass_kg or sum(byid[i].trip_minutes for i in assign.get(v.id,[]))>v.max_minutes for v in fleet)
                duplicate_count=len(flat)-len(set(flat))
                x=outputs[name];diff={"urgent":x["urgent"]-oracle[0],"mass_kg":x["mass_kg"]-oracle[1],"minutes":x["minutes"]+oracle[2]}
                metrics[name]={"optimal":diff=={"urgent":0,"mass_kg":0,"minutes":0},"limit_violations":violations,"repeated_assignments":duplicate_count,"reference_difference":diff}
            output.append({"shift":ci,"scenario":("baseline","v2_minus_5","first_trip_done_v2_minus_5")[variant],"oracle":{"urgent":oracle[0],"mass_kg":oracle[1],"minutes":-oracle[2]},"algorithms":outputs,"assignments":assignment_map,"metrics":metrics})
    summary={name:{"optimal_scenarios":sum(r["metrics"][name]["optimal"] for r in output),"limit_violations":sum(r["metrics"][name]["limit_violations"] for r in output),"repeated_assignments":sum(r["metrics"][name]["repeated_assignments"] for r in output),"reference_difference":{k:sum(r["metrics"][name]["reference_difference"][k] for r in output) for k in ("urgent","mass_kg","minutes")}} for name in ("A","B","C")}
    return {"scenarios":output,"summary":summary}

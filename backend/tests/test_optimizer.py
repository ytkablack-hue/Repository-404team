from greenpulse.optimizer import Point, Vehicle, optimize, counterfactual
from greenpulse.experiments import reference, scenarios

def source():
    return [Point("A","A","Paper",90,30,15),Point("B","B","Plastic",95,20,20),Point("C","C","Glass",88,25,15),Point("D","D","Paper",60,10,10)], [Vehicle("V1",30,20),Vehicle("V2",45,35)]

def test_control_case():
    ps,vs=source(); p=optimize(ps,vs)
    assert p.assignments=={"V1":["A"],"V2":["B","C"]}
    assert len(p.urgent_served)==3 and p.total_mass_kg==75
    assert p.vehicle_minutes=={"V1":15,"V2":35}

def test_breakdown_after_a_completed():
    ps,vs=source(); p=optimize(ps,[vs[0],Vehicle("V2",45,25)],fixed_assignments={"A":"V1"})
    assert p.assignments=={"V1":["A"],"V2":["C","D"]}
    assert p.total_mass_kg==65 and len(p.urgent_served)==2

def test_objective_and_exact_limits():
    p=optimize([Point("urgent","u","x",85,5,5),Point("heavy","h","x",0,5,5)],[Vehicle("V1",10,10),Vehicle("V2",0,0)])
    assert p.assignments["V1"]==["urgent","heavy"]

def test_reference_agrees_and_12_experiments():
    ps,vs=source();best,_=reference(ps,vs);p=optimize(ps,vs)
    assert tuple(p.score)==best
    runs=scenarios();assert len(runs["scenarios"])==12
    assert all("A" in r["algorithms"] and "B" in r["algorithms"] and "C" in r["algorithms"] for r in runs["scenarios"])

def test_no_double_assignment():
    ps,vs=source();p=optimize(ps,vs)
    all_ids=sum(p.assignments.values(),[])
    assert len(all_ids)==len(set(all_ids))

def test_counterfactual_returns_paired_exact_limits():
    ps,vs=source();plan=optimize(ps,vs);result=counterfactual(ps,vs,"D",plan)
    assert result["possible"] is True
    v1=next(x for x in result["paired_changes"] if x["vehicle_id"]=="V1")
    assert v1["mass_kg"]==10 and v1["minutes"]==5

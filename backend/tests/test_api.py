from greenpulse import api
from greenpulse.models import CompleteTripIn, BreakdownIn, VehicleIn, TrafficDelayIn
import pytest
from fastapi import HTTPException

def test_shift_api_idempotency_and_replan(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", tmp_path / "shift.sqlite3")
    api.init()
    plan=api.run_optimize()
    assert plan.assignments=={"V1":["A"],"V2":["B","C"]}
    assert plan.total_mass_kg==75
    complete=api.complete_trip(CompleteTripIn(point_id="A",vehicle_id="V1",actual_mass_kg=30,actual_minutes=15))
    assert complete["status"]=="completed"
    duplicate=api.complete_trip(CompleteTripIn(point_id="A",vehicle_id="V1"))
    assert duplicate["status"]=="already_completed"
    new_plan=api.breakdown(BreakdownIn(vehicle_id="V2",new_max_minutes=25))
    assert new_plan.assignments=={"V1":["A"],"V2":["C","D"]}
    assert new_plan.total_mass_kg==65
    assert api.shift()["completed"][0]["point_id"]=="A"

def test_validation_and_analytics(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", tmp_path / "shift.sqlite3")
    api.init()
    from pydantic import ValidationError
    try: VehicleIn(id="V1",max_mass_kg=-1,max_minutes=10)
    except ValidationError: pass
    else: assert False, "Negative vehicle limits must be rejected"
    data=api.analytics()
    assert len(data["scenarios"])==12
    assert data["summary"]["C"]["optimal_scenarios"]==12

def test_traffic_changes_trip_time_and_outage_removes_vehicle(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path/"shift.sqlite3");api.init()
    result=api.apply_traffic(TrafficDelayIn(point_ids=["A"],delay_minutes=10))
    assert result["updated_points"]==["A"]
    assert next(p for p in api.get_points() if p.id=="A").trip_minutes==25
    api.put_vehicle("V2",VehicleIn(id="V2",max_mass_kg=45,max_minutes=35,available=False))
    plan=api.run_optimize()
    assert plan.assignments["V2"]==[]

def test_traffic_cannot_rewrite_completed_operation(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path/"shift.sqlite3");api.init()
    api.complete_trip(CompleteTripIn(point_id="A",vehicle_id="V1"))
    with pytest.raises(HTTPException) as err:
        api.apply_traffic(TrafficDelayIn(point_ids=["A"],delay_minutes=5))
    assert err.value.status_code==409

from greenpulse import api
from greenpulse.models import CompleteTripIn, BreakdownIn, VehicleIn, TrafficDelayIn, CityLayoutIn, RouteStatusIn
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

def test_world_layout_is_backend_canonical_and_spatial_coords_survive_updates(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path/"world.sqlite3");api.init()
    before=api.get_points();assert all(point.x is not None and point.y is not None and point.z is not None for point in before)
    instance={"id":"road-main","type":"road","x":0,"y":0.02,"z":0,"rotation":0,"sx":12,"sy":0.2,"sz":4,"color":"#303a3a","metadata":{}}
    layout=CityLayoutIn(seed=73,bounds_radius=230,roads=[instance],sidewalks=[],buildings=[],parks=[],tree_trunks=[],tree_crowns=[],lamps=[])
    saved=api.put_world(layout);assert saved["seed"]==73 and saved["layout"]["roads"][0]["id"]=="road-main"
    canonical=api.get_points();point=canonical[0];changed=point.model_copy(update={"fill_percent":point.fill_percent-1})
    api.put_points([changed,*canonical[1:]])
    after=next(row for row in api.get_points() if row.id==point.id)
    assert (after.x,after.y,after.z)==(point.x,point.y,point.z)

def test_backend_builds_road_routes_and_tracks_route_status(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path/"routes.sqlite3");api.init()
    def road(identifier,x,z,sx,sz):return {"id":identifier,"type":"road","x":x,"y":.02,"z":z,"rotation":0,"sx":sx,"sy":.18,"sz":sz,"color":"#303a3a","metadata":{}}
    layout=CityLayoutIn(seed=2031,bounds_radius=230,roads=[road("main",0,0,100,8),road("north",0,-20,100,8),road("west",-50,-10,8,20),road("east",50,-10,8,20)],sidewalks=[],buildings=[],parks=[],tree_trunks=[],tree_crowns=[],lamps=[])
    api.put_world(layout);plan=api.run_optimize();routes=api.get_routes()
    assert len(routes)==sum(bool(ids) for ids in plan.assignments.values())
    first=routes[0];assert first["status"]=="planned" and len(first["points"])>len(first["stops"])
    assert first["points"][0]==first["start"] and first["points"][-1]==first["end"]
    assert [stop["container_id"] for stop in first["stops"]]==first["waypoint_ids"]
    assert all(stop["requires_approval"] for stop in first["stops"])
    started=api.start_routes();assert all(route["status"]=="running" for route in started)
    completed=api.set_route_status(first["id"],RouteStatusIn(status="completed"));assert completed["status"]=="completed"

def test_generated_fleet_relocates_to_the_new_depot_parking(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path/"parking.sqlite3");api.init()
    vehicles=api.get_vehicles()
    assert all(1<=vehicle.x<=15 and 5<=vehicle.z<=13 for vehicle in vehicles)
    assert len({(round(vehicle.x),round(vehicle.z)) for vehicle in vehicles})==len(vehicles)

def test_legacy_seeded_city_gets_connected_depot_access_once():
    layout={"roads":[{"id":f"road-{index+1:03}","metadata":{}} for index in range(16)]}
    assert api._upgrade_saved_city(layout) is True
    assert len(layout["roads"])==27
    assert any(road["id"]=="road-v2-depot-east-drive" and road["metadata"]["depot_access_version"]==3 for road in layout["roads"])
    assert api._upgrade_saved_city(layout) is False

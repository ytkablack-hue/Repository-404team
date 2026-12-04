from __future__ import annotations
import json, os, sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import PointIn, VehicleIn, LimitsIn, CompleteTripIn, BreakdownIn, TrafficDelayIn, CityLayoutIn, RouteStatusIn
from .optimizer import Point, Vehicle, optimize, counterfactual
from .experiments import scenarios
from .spatial import ensure_generated_positions, site_descriptor
from .routing import build_routes

DB_PATH = Path(os.environ.get("GREENPULSE_DB", Path(__file__).resolve().parents[1] / "greenpulse.sqlite3"))
@contextmanager
def db():
    con=sqlite3.connect(DB_PATH); con.row_factory=sqlite3.Row
    try:
        yield con; con.commit()
    finally: con.close()
def init():
    with db() as c:
        c.executescript("CREATE TABLE IF NOT EXISTS points(id TEXT PRIMARY KEY,data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS vehicles(id TEXT PRIMARY KEY,data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,data TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS completed(point_id TEXT PRIMARY KEY,vehicle_id TEXT NOT NULL,actual_mass REAL,actual_minutes REAL); CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);")
        c.execute("INSERT OR IGNORE INTO meta VALUES ('world_seed','2031')")
        c.execute("INSERT OR IGNORE INTO meta VALUES ('world_layout','null')")
        c.execute("INSERT OR IGNORE INTO meta VALUES ('route_statuses','{}')")
        if c.execute("SELECT count(*) FROM points").fetchone()[0]==0:
            seed=[PointIn(id="A",name="Paper North",material="Paper",fill_percent=90,mass_kg=30,trip_minutes=15),PointIn(id="B",name="Plastic Yard",material="Plastic",fill_percent=95,mass_kg=20,trip_minutes=20),PointIn(id="C",name="Glass Dock",material="Glass",fill_percent=88,mass_kg=25,trip_minutes=15),PointIn(id="D",name="Paper South",material="Paper",fill_percent=60,mass_kg=10,trip_minutes=10)]
            for p in seed:c.execute("INSERT INTO points VALUES (?,?)",(p.id,p.model_dump_json()))
        if c.execute("SELECT count(*) FROM vehicles").fetchone()[0]==0:
            for v in [VehicleIn(id="V1",max_mass_kg=30,max_minutes=20),VehicleIn(id="V2",max_mass_kg=45,max_minutes=35)]:c.execute("INSERT INTO vehicles VALUES (?,?)",(v.id,v.model_dump_json()))
        c.execute("INSERT OR IGNORE INTO meta VALUES ('shift_state','READY')")
        seed=int(c.execute("SELECT value FROM meta WHERE key='world_seed'").fetchone()[0])
        point_rows=[PointIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM points ORDER BY id")]
        for point in ensure_generated_positions(point_rows,"container",seed):c.execute("UPDATE points SET data=? WHERE id=?",(point.model_dump_json(),point.id))
        vehicle_rows=[VehicleIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM vehicles ORDER BY id")]
        for vehicle in ensure_generated_positions(vehicle_rows,"truck",seed):c.execute("UPDATE vehicles SET data=? WHERE id=?",(vehicle.model_dump_json(),vehicle.id))
init()
app=FastAPI(title="GREENPULSE Dispatch API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],allow_methods=["*"] ,allow_headers=["*"])
def all_models(table, cls):
    with db() as c:return [cls.model_validate_json(r[0]) for r in c.execute(f"SELECT data FROM {table} ORDER BY id")]
def event(kind,data):
    with db() as c:c.execute("INSERT INTO events(kind,data) VALUES (?,?)",(kind,json.dumps(data)))
def current_state():
    with db() as c:return c.execute("SELECT value FROM meta WHERE key='shift_state'").fetchone()[0]
def state(value):
    with db() as c:c.execute("UPDATE meta SET value=? WHERE key='shift_state'",(value,))
def fixed():
    with db() as c:return {r[0]:r[1] for r in c.execute("SELECT point_id,vehicle_id FROM completed")}
def build():
    ps=[Point(p.id,p.name,p.material,p.fill_percent,p.mass_kg,p.trip_minutes,p.urgent) for p in get_points()]
    with db() as c: actual={r[0]:(r[1],r[2]) for r in c.execute("SELECT point_id,actual_mass,actual_minutes FROM completed")}
    ps=[Point(p.id,p.name,p.material,p.fill_percent,actual[p.id][0] if p.id in actual and actual[p.id][0] is not None else p.mass_kg,actual[p.id][1] if p.id in actual and actual[p.id][1] is not None else p.trip_minutes,p.urgent) for p in ps]
    return ps,[Vehicle(v.id,v.max_mass_kg,v.max_minutes,v.available) for v in get_vehicles()]

@app.get("/api/health")
def health():return {"status":"ok","shift_state":current_state()}
@app.get("/api/world")
def get_world():
    with db() as c:
        seed=int(c.execute("SELECT value FROM meta WHERE key='world_seed'").fetchone()[0])
        layout=json.loads(c.execute("SELECT value FROM meta WHERE key='world_layout'").fetchone()[0])
        if _upgrade_saved_city(layout):
            c.execute("UPDATE meta SET value=? WHERE key='world_layout'",(json.dumps(layout,separators=(",",":")),))
    return {"seed":seed,"bounds_radius":230.0,"site":site_descriptor(seed),"layout":layout}

def _upgrade_saved_city(layout:dict|None)->bool:
    roads=(layout or {}).get("roads",[])
    marked=[road for road in roads if road.get("metadata",{}).get("depot_access_version")]
    version=max((road.get("metadata",{}).get("depot_access_version",0) for road in marked),default=0)
    if version>=3:return False
    if version==2:
        for road in marked:road["metadata"]["depot_access_version"]=3
        for road in roads:
            if road.get("id")=="road-v2-depot-inner-east-aisle":road.update({"x":17.2,"sx":3.2,"z":0.0,"sz":28.0})
            elif road.get("id")=="road-v2-depot-east-drive":road.update({"x":22.6,"sx":11.2})
        return True
    generated=bool(roads) and len(roads)==16 and all(road.get("id","").startswith("road-") for road in roads)
    if not generated:return False
    additions=[
        ("inner-street-west",-25,.025,0,7,.17,100),("inner-street-east",25,.025,0,7,.17,100),
        ("inner-street-north",0,.025,-24,100,.17,7),("inner-street-south",0,.025,24,100,.17,7),
        ("depot-east-drive",23,.06,0,10,.2,6),("depot-inner-east-aisle",18.5,.05,-7,4,.2,14),
        ("depot-container-row-a",0,.05,-14,37,.2,4),("depot-container-row-b",0,.05,-5.2,37,.2,4),
        ("depot-inner-south-aisle",9.25,.05,14,18.5,.2,4),("depot-south-connector",0,.05,15.5,4,.2,3),
        ("depot-south-drive",0,.05,17,6,.2,6),
    ]
    for name,x,y,z,sx,sy,sz in additions:
        roads.append({"id":f"road-v2-{name}","type":"road","x":x,"y":y,"z":z,"rotation":0,"sx":sx,"sy":sy,"sz":sz,"color":"#363f3d","metadata":{"depot_access_version":3}})
    return True
@app.put("/api/world")
def put_world(layout:CityLayoutIn):
    data=layout.model_dump(mode="json")
    with db() as c:
        c.execute("UPDATE meta SET value=? WHERE key='world_seed'",(str(layout.seed),))
        c.execute("UPDATE meta SET value=? WHERE key='world_layout'",(json.dumps(data,separators=(",",":")),))
        c.execute("UPDATE meta SET value='{}' WHERE key='route_statuses'")
        points=[PointIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM points ORDER BY id")]
        vehicles=[VehicleIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM vehicles ORDER BY id")]
        for point in ensure_generated_positions(points,"container",layout.seed):c.execute("UPDATE points SET data=? WHERE id=?",(point.model_dump_json(),point.id))
        for vehicle in ensure_generated_positions(vehicles,"truck",layout.seed):c.execute("UPDATE vehicles SET data=? WHERE id=?",(vehicle.model_dump_json(),vehicle.id))
    event("world_updated",{"seed":layout.seed,"object_counts":{"roads":len(layout.roads),"buildings":len(layout.buildings),"parks":len(layout.parks)}})
    return get_world()
@app.get("/api/points")
def get_points():return all_models("points",PointIn)
@app.put("/api/points")
def put_points(points:list[PointIn]):
    ids=[x.id for x in points]
    if len(ids)!=len(set(ids)):raise HTTPException(422,"Point IDs must be unique")
    with db() as c:
        existing={item.id:item for item in [PointIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM points")]} 
        preserved=[]
        for point in points:
            old=existing.get(point.id)
            if old and point.x is None and old.x is not None:
                point=point.model_copy(update={"x":old.x,"y":old.y,"z":old.z,"rotation":old.rotation,"metadata":old.metadata})
            preserved.append(point)
        seed=int(c.execute("SELECT value FROM meta WHERE key='world_seed'").fetchone()[0])
        points=ensure_generated_positions(preserved,"container",seed)
        completed={x[0] for x in c.execute("SELECT point_id FROM completed")}
        if completed-set(ids):raise HTTPException(409,"Cannot remove completed points")
        c.execute("DELETE FROM points");c.executemany("INSERT INTO points VALUES (?,?)",[(p.id,p.model_dump_json()) for p in points])
        c.execute("UPDATE meta SET value='{}' WHERE key='route_statuses'")
    event("points_updated",{"count":len(points)});return points
@app.get("/api/vehicles")
def get_vehicles():return all_models("vehicles",VehicleIn)
@app.put("/api/vehicles/{vehicle_id}")
def put_vehicle(vehicle_id:str,v:VehicleIn):
    if vehicle_id!=v.id:raise HTTPException(422,"Path ID must match body ID")
    with db() as c:
        if not c.execute("SELECT 1 FROM vehicles WHERE id=?",(vehicle_id,)).fetchone():raise HTTPException(404,"Vehicle not found")
        current=[VehicleIn.model_validate_json(row[0]) for row in c.execute("SELECT data FROM vehicles ORDER BY id")]
        old=next(item for item in current if item.id==vehicle_id)
        if v.x is None and old.x is not None:
            v=v.model_copy(update={"x":old.x,"y":old.y,"z":old.z,"rotation":old.rotation,"metadata":old.metadata})
        current=[v if item.id==vehicle_id else item for item in current]
        seed=int(c.execute("SELECT value FROM meta WHERE key='world_seed'").fetchone()[0])
        for vehicle in ensure_generated_positions(current,"truck",seed):c.execute("UPDATE vehicles SET data=? WHERE id=?",(vehicle.model_dump_json(),vehicle.id))
        c.execute("UPDATE meta SET value='{}' WHERE key='route_statuses'")
    event("limits_changed",v.model_dump());state("DISRUPTED" if fixed() else "PLANNED");return v
@app.post("/api/optimize")
def run_optimize():
    ps,vs=build();plan=optimize(ps,vs,fixed_assignments=fixed())
    with db() as c: previous=c.execute("SELECT data FROM events WHERE kind='plan_created' ORDER BY id DESC LIMIT 1").fetchone()
    changes=None
    if previous:
        old=json.loads(previous[0]).get("assignments",{})
        changes={vid:{"added":sorted(set(plan.assignments.get(vid,[]))-set(old.get(vid,[]))),"removed":sorted(set(old.get(vid,[]))-set(plan.assignments.get(vid,[])))} for vid in plan.assignments}
        if any(change["added"] or change["removed"] for change in changes.values()):
            with db() as c:c.execute("UPDATE meta SET value='{}' WHERE key='route_statuses'")
    state("IN_PROGRESS" if fixed() else "PLANNED");event("plan_created",{"algorithm":"exact_joint","objective":plan.objective,"assignments":plan.assignments,"changes_from_previous":changes,"computed_at":datetime.now(timezone.utc).isoformat()});return plan

@app.get("/api/routes")
def get_routes():
    with db() as c:
        layout=json.loads(c.execute("SELECT value FROM meta WHERE key='world_layout'").fetchone()[0])
        statuses=json.loads(c.execute("SELECT value FROM meta WHERE key='route_statuses'").fetchone()[0])
    assignments=optimize(*build(),fixed_assignments=fixed()).assignments
    return build_routes(assignments,get_vehicles(),get_points(),layout,statuses)

@app.post("/api/routes/start")
def start_routes():
    routes=get_routes()
    if not routes:raise HTTPException(409,"No routable assignments. Create a world layout and optimize the shift first.")
    with db() as c:
        statuses=json.loads(c.execute("SELECT value FROM meta WHERE key='route_statuses'").fetchone()[0])
        for route in routes:
            if route["status"] in ("planned","paused","waiting"):
                statuses[route["id"]]="running"
        c.execute("UPDATE meta SET value=? WHERE key='route_statuses'",(json.dumps(statuses,separators=(",",":")),))
    event("routes_started",{"route_ids":[route["id"] for route in routes]})
    return get_routes()

@app.put("/api/routes/{route_id}/status")
def set_route_status(route_id:str,request:RouteStatusIn):
    routes=get_routes()
    if route_id not in {route["id"] for route in routes}:raise HTTPException(404,"Route not found")
    with db() as c:
        statuses=json.loads(c.execute("SELECT value FROM meta WHERE key='route_statuses'").fetchone()[0])
        statuses[route_id]=request.status
        c.execute("UPDATE meta SET value=? WHERE key='route_statuses'",(json.dumps(statuses,separators=(",",":")),))
    event("route_status_changed",{"route_id":route_id,"status":request.status})
    return next(route for route in get_routes() if route["id"]==route_id)
@app.post("/api/trips/complete")
def complete_trip(req:CompleteTripIn):
    ps,vs=build();by={p.id:p for p in ps}
    if req.point_id not in by or req.vehicle_id not in {v.id for v in vs}:raise HTTPException(404,"Point or vehicle not found")
    with db() as c:
        if c.execute("SELECT 1 FROM completed WHERE point_id=?",(req.point_id,)).fetchone():return {"status":"already_completed","point_id":req.point_id}
        plan=optimize(ps,vs,fixed_assignments=fixed())
        if req.point_id not in plan.assignments[req.vehicle_id]:raise HTTPException(409,"Point is not assigned to this vehicle")
        c.execute("INSERT INTO completed VALUES (?,?,?,?)",(req.point_id,req.vehicle_id,req.actual_mass_kg,req.actual_minutes))
        c.execute("UPDATE meta SET value='{}' WHERE key='route_statuses'")
    state("IN_PROGRESS");event("trip_completed",req.model_dump());return {"status":"completed","point_id":req.point_id,"plan":optimize(ps,vs,fixed_assignments=fixed())}
@app.post("/api/breakdown")
def breakdown(req:BreakdownIn):
    vs=get_vehicles();v=next((x for x in vs if x.id==req.vehicle_id),None)
    if not v:raise HTTPException(404,"Vehicle not found")
    put_vehicle(req.vehicle_id,v.model_copy(update={"max_minutes":req.new_max_minutes}))
    state("DISRUPTED");ps,vs=build();plan=optimize(ps,vs,fixed_assignments=fixed());event("breakdown",req.model_dump());return plan
@app.post("/api/simulation/traffic")
def apply_traffic(req:TrafficDelayIn):
    points=get_points();ids={p.id for p in points}
    if len(set(req.point_ids))!=len(req.point_ids):raise HTTPException(422,"Point IDs must be unique")
    unknown=set(req.point_ids)-ids
    if unknown:raise HTTPException(404,f"Unknown points: {', '.join(sorted(unknown))}")
    completed_ids=set(fixed())
    if completed_ids.intersection(req.point_ids):raise HTTPException(409,"Traffic cannot change trips that are already completed")
    updated=[p.model_copy(update={"trip_minutes":p.trip_minutes+req.delay_minutes}) if p.id in req.point_ids else p for p in points]
    put_points(updated);event("traffic_delay",{"point_ids":req.point_ids,"delay_minutes":req.delay_minutes,"model":"per_trip_time_delta"})
    return {"updated_points":req.point_ids,"delay_minutes":req.delay_minutes,"model":"per_trip_time_delta"}
@app.post("/api/limits")
def change_limits(req:LimitsIn):
    vs=get_vehicles();v=next((x for x in vs if x.id==req.vehicle_id),None)
    if not v:raise HTTPException(404,"Vehicle not found")
    return put_vehicle(req.vehicle_id,v.model_copy(update={"max_mass_kg":req.max_mass_kg,"max_minutes":req.max_minutes}))
@app.get("/api/counterfactual/{point_id}")
def why_not(point_id:str):
    ps,vs=build()
    try:return counterfactual(ps,vs,point_id,optimize(ps,vs,fixed_assignments=fixed()),fixed_assignments=fixed())
    except ValueError as e:raise HTTPException(422,str(e))
@app.get("/api/analytics")
def analytics():return scenarios()
@app.get("/api/history")
def history():
    with db() as c:return [dict(id=r[0],kind=r[1],data=json.loads(r[2]),created_at=r[3]) for r in c.execute("SELECT id,kind,data,created_at FROM events ORDER BY id DESC LIMIT 100")]
@app.get("/api/shift")
def shift():
    with db() as c:done=[dict(point_id=r[0],vehicle_id=r[1],actual_mass_kg=r[2],actual_minutes=r[3]) for r in c.execute("SELECT * FROM completed")]
    return {"state":current_state(),"completed":done}
@app.post("/api/shift/complete")
def complete_shift():
    state("COMPLETED");event("shift_completed",{"completed_count":len(fixed())})
    return shift()

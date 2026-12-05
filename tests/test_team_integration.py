import random
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.models import Point, Shift, Truck
from backend.planning import make_plan
from backend.reference import reference
from backend.team_api import create_team_app


class TeamIntegrationChecks(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.path=Path(self.directory.name)/"team.sqlite3"
        self.client=TestClient(create_team_app(self.path))

    def tearDown(self):
        self.client.close();self.directory.cleanup()

    def request(self,method,path,body=None,status=200):
        r=self.client.request(method,"/api"+path,**({"json":body} if body is not None else {}))
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    def test_coin_contract_and_persistence(self):
        self.assertEqual(len(self.request("GET","/points")),4)
        p=self.request("GET","/plan")
        self.assertEqual((len(p["urgent_served"]),p["total_mass_kg"],p["objective"]["total_minutes"]),(3,75,50))
        self.assertEqual(p["assignments"],{"V1":["A"],"V2":["B","C"]})
        self.assertEqual(self.request("GET","/analytics")["summary"]["C"]["optimal_scenarios"],12)
        self.assertEqual(len(self.request("GET","/analytics")["scenarios"]),12)
        with TestClient(create_team_app(self.path)) as client:
            self.assertEqual(client.get("/api/snapshot").json(),self.request("GET","/snapshot"))

    def test_done_breakdown_preview_cancel_and_confirm(self):
        self.request("POST","/trips/complete",dict(point_id="A",vehicle_id="V1"))
        p=self.request("POST","/breakdown",dict(vehicle_id="V2",new_max_minutes=25))
        self.assertEqual((len(p["urgent_served"]),p["total_mass_kg"]),(2,65))
        before=self.request("GET","/snapshot")
        r=self.request("POST","/recovery",dict(version=before["shift"]["version"]))
        option=r["recommendations"]["time_limit"][0]
        self.assertEqual((option["truck_id"],option["increase"],option["plan"]["urgent"]),("V2",10,3))
        self.assertEqual(before,self.request("GET","/snapshot"))
        req=dict(version=r["version"],dimension="time_limit",truck_id="V2")
        p=self.request("POST","/recovery/apply",req)
        self.assertEqual(len(p["urgent_served"]),3)
        self.assertEqual(before["shift"]["completed"],self.request("GET","/snapshot")["shift"]["completed"])
        self.request("POST","/recovery/apply",req,status=409)

    def test_invalid_input_preserves_snapshot_and_history(self):
        self.request("POST","/trips/complete",dict(point_id="A",vehicle_id="V1",actual_mass_kg=31,actual_minutes=16))
        before=self.request("GET","/snapshot")
        points=self.request("GET","/points");points[0]["mass_kg"]=32
        self.request("PUT","/points",points,status=409)
        points=self.request("GET","/points");points[1]["fill_percent"]=101
        self.request("PUT","/points",points,status=422)
        points=self.request("GET","/points");points[1]["id"]="A"
        self.request("PUT","/points",points,status=422)
        self.request("POST","/simulation/traffic",dict(point_ids=["A"],delay_minutes=10),status=409)
        self.request("POST","/trips/complete",dict(point_id="A",vehicle_id="V1"),status=409)
        self.assertEqual(before,self.request("GET","/snapshot"))
        self.assertTrue(self.request("GET","/history"))

    def test_traffic_unavailable_and_overrun_replan(self):
        self.request("POST","/trips/complete",dict(point_id="A",vehicle_id="V1"))
        self.request("POST","/simulation/traffic",dict(point_ids=["B"],delay_minutes=10))
        v=self.request("GET","/vehicles")[0];v["max_mass_kg"]=25;v["available"]=False
        self.request("PUT","/vehicles/V1",v)
        p=self.request("GET","/plan")
        self.assertEqual(p["assignments"]["V1"],[])
        self.assertEqual(p["vehicle_loads"]["V1"]["excess_mass"],5)
        self.assertEqual(p["vehicle_loads"]["V1"]["actual_mass"],30)
        v=self.request("GET","/vehicles")[1];v["available"]=False
        self.request("PUT","/vehicles/V2",v)
        self.assertFalse(any(self.request("GET","/plan")["assignments"].values()))

    def test_one_three_trucks_and_finish_reset(self):
        for count in (1,3):
            vs=[dict(id=f"T{i}",max_mass_kg=50,max_minutes=35,available=True) for i in range(count)]
            self.request("PUT","/vehicles",vs)
            self.assertEqual(len(self.request("GET","/plan")["assignments"]),count)
        self.request("POST","/shift/complete",{})
        self.assertEqual(self.request("GET","/shift")["state"],"COMPLETED")
        self.request("POST","/optimize",status=409)
        version=self.request("GET","/shift")["version"]
        self.request("POST","/shift/reset",dict(version=version,mode="single"))
        self.assertEqual(len(self.request("GET","/vehicles")),1)
        self.assertGreater(len(self.request("GET","/history")),1)

    def test_pruned_search_against_independent_oracle_120_shifts(self):
        rng=random.Random(404)
        for i in range(120):
            shift=Shift(points=[Point(id=f"P{j}",name="point",material="paper",fill=rng.choice([84,85,95]),
                mass=rng.randint(1,12)/10,time=rng.randint(1,12)/10) for j in range(rng.randint(0,6))],
                trucks=[Truck(id=f"T{k}",mass_limit=rng.randint(0,35)/10,time_limit=rng.randint(0,35)/10,
                              available=rng.choice([True,True,False])) for k in range(i%3+1)])
            a=make_plan(shift);b=make_plan(shift,reference)
            self.assertEqual((a["urgent"],a["mass"],a["time"]),(b["urgent"],b["mass"],b["time"]),i)


    def test_new_coin_world_routes_and_visual_state_are_separate(self):
        before=self.request("GET","/snapshot")
        world=dict(seed=2031,bounds_radius=230,roads=[dict(id="road",type="road",x=0,y=0,z=0,sx=100,sy=.1,sz=10,color="#333")],sidewalks=[],buildings=[],parks=[],tree_trunks=[],tree_crowns=[],lamps=[])
        self.request("PUT","/world",world)
        self.assertEqual(self.request("GET","/world")["layout"]["seed"],2031)
        self.assertTrue(all(isinstance(p["x"],(int,float)) for p in self.request("GET","/points")))
        routes=self.request("GET","/routes")
        self.assertEqual(len(routes),2)
        self.assertEqual(sum(len(r["container_ids"]) for r in routes),3)
        self.assertTrue(all(r["points"] for r in routes))
        self.assertTrue(all(r["status"]=="running" for r in self.request("POST","/routes/start",{})))
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda r:self.client.put("/api/routes/"+r["id"]+"/status",json={"status":"paused"}),routes))
        self.assertTrue(all(r.status_code==200 for r in results))
        self.assertTrue(all(r["status"]=="paused" for r in self.request("GET","/routes")))
        self.request("PUT","/routes/unknown/status",dict(status="running"),status=404)
        self.request("PUT","/routes/"+routes[0]["id"]+"/status",dict(status="invalid"),status=422)
        self.assertEqual(before,self.request("GET","/snapshot"))
        bad={**world,"buildings":world["roads"]}
        self.request("PUT","/world",bad,status=422)
        self.assertEqual(world["seed"],self.request("GET","/world")["seed"])

    def test_visual_positions_persist_and_partial_coordinates_rejected(self):
        values=self.request("GET","/points");values[0].update(x=12,y=0,z=14)
        self.request("PUT","/points",values)
        self.assertEqual(self.request("GET","/points")[0]["x"],12)
        before=self.request("GET","/snapshot")
        values[0]["y"]=None
        self.request("PUT","/points",values,status=422)
        self.assertEqual(before,self.request("GET","/snapshot"))

    def test_memory_counters_are_read_only_and_optional_on_windows(self):
        before=self.request("GET","/snapshot")
        counters=self.request("GET","/runtime")
        self.assertEqual(len(counters),5)
        self.assertTrue(all(v is None or (isinstance(v,int) and v>=0) for v in counters.values()))
        self.assertEqual(before,self.request("GET","/snapshot"))

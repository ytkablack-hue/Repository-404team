import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

from backend.team_api import create_team_app
from backend.core_bridge import core, core_shift
from backend.demos import scenario


class DemoCoreChecks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.client=TestClient(create_team_app(Path(self.temp.name)/"main.sqlite3"))
        self.demo={"X-GreenPulse-Workspace":"demo"}

    def tearDown(self):
        self.client.close();self.temp.cleanup()

    def req(self,method,path,body=None,demo=False,status=200):
        r=self.client.request(method,"/api"+path,headers=self.demo if demo else {},
                              **({"json":body} if body is not None else {}))
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    def test_four_real_scenarios_and_main_isolation(self):
        main=self.req("GET","/snapshot")
        one=self.req("POST","/demo/load/1")
        self.assertEqual(one["assignments"],{"V1":["B","C"]})
        compare=self.req("POST","/core/compare_modes",{},True)
        self.assertEqual(compare["modes"]["A"]["vehicles"][0]["selected"],["A","D"])
        self.assertEqual([compare["modes"][k]["urgent"] for k in "AC"],[1,2])
        two=self.req("POST","/demo/load/2")
        self.assertEqual((two["assignments"],two["total_mass_kg"]),({"V1":["A"],"V2":["B","C"]},75))
        self.req("POST","/trips/complete",{"point_id":"A","vehicle_id":"V1"},True)
        self.assertEqual(len(self.req("GET","/shift",demo=True)["completed"]),1)
        three=self.req("POST","/demo/load/3")
        self.assertEqual((len(three["urgent_served"]),three["total_mass_kg"]),(2,65))
        before=self.req("GET","/snapshot",demo=True)
        recovery=self.req("POST","/recovery",{"version":three["version"]},True)
        option=recovery["recommendations"]["time_limit"][0]
        self.assertEqual((option["truck_id"],option["increase"],option["plan"]["urgent"]),("V2",10,3))
        self.assertEqual(before,self.req("GET","/snapshot",demo=True))
        restored=self.req("POST","/recovery/apply",dict(version=three["version"],truck_id="V2",dimension="time_limit"),True)
        self.assertEqual(len(restored["urgent_served"]),3)
        self.assertEqual(before["shift"]["completed"],self.req("GET","/snapshot",demo=True)["shift"]["completed"])
        self.req("POST","/demo/load/4")
        compare=self.req("POST","/core/compare_modes",{},True)["modes"]
        self.assertGreater((compare["C"]["urgent"],compare["C"]["mass_kg"],-compare["C"]["time_min"]),
                           (compare["B"]["urgent"],compare["B"]["mass_kg"],-compare["B"]["time_min"]))
        self.assertEqual(main,self.req("GET","/snapshot"))
        self.req("POST","/demo/load/2")
        self.assertEqual(self.req("GET","/shift",demo=True)["completed"],[])
        self.assertEqual(main,self.req("GET","/snapshot"))

    def test_validation_risk_and_large_switch_are_real(self):
        self.req("POST","/core/validate",{"shift":{"points":"bad"}},status=422)
        self.req("POST","/demo/load/2")
        r=self.req("POST","/core/risk",{},True)
        self.assertTrue(r["ok"])
        self.assertGreater(r["p_all_ok"],0)
        self.assertLess(r["p_all_ok"],1)
        self.assertEqual(r["model"]["scenarios"],20000)
        r=self.req("POST","/demo/load/100")
        self.assertIn(r["model"],{"nn_v2","heuristic"})
        self.assertFalse(r["optimal_guaranteed"])
        snap=self.req("GET","/snapshot",demo=True)
        self.assertEqual(len(snap["shift"]["points"]),100)
        self.assertFalse(any(row["excess_mass"] or row["excess_time"] for row in snap["plan"]["trucks"]))
        assigned=[i for ids in r["assignments"].values() for i in ids]
        self.assertEqual(len(assigned),len(set(assigned)))
        self.req("POST","/recovery",dict(version=r["version"]),True,status=422)

    def test_crossing_urgency_threshold_and_bad_data_preserve_plan(self):
        self.req("POST","/demo/load/2")
        points=self.req("GET","/points",demo=True)
        points[1]["fill_percent"]=84  # supplied urgent flag is derived, never overrides the threshold
        self.req("PUT","/points",points,True)
        self.assertNotIn("B",self.req("GET","/plan",demo=True)["urgent_served"])
        before=self.req("GET","/snapshot",demo=True)
        points[1]["mass_kg"]=0
        self.req("PUT","/points",points,True,status=422)
        self.assertEqual(before,self.req("GET","/snapshot",demo=True))

    def test_core_validate_and_exact_metadata(self):
        shift,_=scenario("2")
        self.assertTrue(core().validate(core_shift(shift))["ok"])
        plan=core().plan(core_shift(shift))
        self.assertEqual(plan["model"],"exact")
        self.assertTrue(plan["optimal_guaranteed"])
        self.assertEqual((plan["urgent"],plan["mass_kg"]),(3,75))

    def test_demo_json_input_edits_time_and_protects_history(self):
        main=self.req("GET","/snapshot")
        self.req("POST","/demo/load/2")
        body=self.req("GET","/snapshot",demo=True)["shift"]
        body["points"][1]["time"]=30
        body["points"].append(dict(id="E",name="E",material="paper",fill=0,mass=1000,time=1000))
        updated=self.req("PUT","/demo/input",body,True)
        self.assertEqual((len(updated["urgent_served"]),updated["total_mass_kg"]),(2,65))
        self.assertTrue(all("position" in p for p in self.req("GET","/points",demo=True)))
        self.req("PUT","/demo/input",body,True,status=409)
        body=self.req("GET","/snapshot",demo=True)["shift"]
        body["points"][1]["id"]="A"
        self.req("PUT","/demo/input",body,True,status=422)
        self.req("POST","/trips/complete",dict(point_id="A",vehicle_id="V1"),True)
        before=self.req("GET","/snapshot",demo=True)
        body=before["shift"].copy();body["completed"]=[]
        self.req("PUT","/demo/input",body,True,status=409)
        self.assertEqual(before,self.req("GET","/snapshot",demo=True))
        self.assertEqual(main,self.req("GET","/snapshot"))

    def test_legacy_plan_never_claims_invented_model_timing(self):
        from backend.storage import Store
        path=Path(self.temp.name)/"legacy.sqlite3"
        data=self.req("GET","/snapshot")
        for field in ("core","model","model_reason","optimal_guaranteed","calc_ms"):
            data["plan"].pop(field,None)
        Store(path).write(0,data)
        with TestClient(create_team_app(path)) as client:
            p=client.get("/api/plan").json()
            self.assertEqual(p["model"],"unknown")
            self.assertIsNone(p["calc_ms"])
            p=client.post("/api/optimize").json()
            self.assertEqual(p["model"],"exact")
            self.assertTrue(p["optimal_guaranteed"])

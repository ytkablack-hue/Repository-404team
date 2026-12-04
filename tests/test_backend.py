import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api import create_app, initial
from backend.models import CompletedVisit, Shift
from backend.planning import make_plan, team_solver
from backend.reference import reference


class OracleChecks(unittest.TestCase):
    solver = staticmethod(reference)
    def test_official_single_controls(self):
        for mass, time, ids, urgent, kg, minutes in (
            (50, 35, ["A", "B"], 2, 50, 35), (50, 30, ["A", "D"], 1, 40, 25),
            (50, 9, [], 0, 0, 0), (45, 35, ["B", "C"], 2, 45, 35)):
            with self.subTest(mass=mass, time=time):
                s = initial()
                s.trucks[0].mass_limit, s.trucks[0].time_limit = mass, time
                plan = make_plan(s, self.solver)
                self.assertEqual(plan["trucks"][0]["planned"], ids)
                self.assertEqual((plan["urgent"], plan["mass"], plan["time"]), (urgent, kg, minutes))

    def test_fleet_and_breakdown(self):
        s = initial("fleet")
        self.assertEqual(self.solver(s), {"M1": ["A"], "M2": ["B", "C"]})
        s.completed.append(CompletedVisit(point_id="A", truck_id="M1", mass=30, time=15, fill=90, sequence=1))
        s.trucks[1].time_limit = 25
        plan = make_plan(s, self.solver)
        self.assertEqual(self.solver(s), {"M1": [], "M2": ["C", "D"]})
        self.assertEqual((plan["urgent"], plan["mass"], plan["time"]), (2, 65, 40))

    def test_boundary_and_ties(self):
        s = initial()
        s.points = s.points[:2]
        for p in s.points:
            p.mass, p.time, p.fill = 10, 10, 85
        s.trucks[0].mass_limit = 10
        self.assertEqual(self.solver(s)["M1"], ["A"])
        s.points[0].fill = 84.99
        self.assertEqual(self.solver(s)["M1"], ["B"])
        s.points[0].fill = 85
        s.points[0].time = 11
        self.assertEqual(self.solver(s)["M1"], ["B"])
        s.points[0].mass = 9
        self.assertEqual(self.solver(s)["M1"], ["B"])

    def test_deferred_reasons_and_bad_solver(self):
        s = initial()
        plan = make_plan(s, self.solver)
        self.assertEqual(next(p for p in plan["deferred"] if p["point_id"] == "C")["reasons"], {"M1": ["mass", "time"]})
        for output in ({"M1": ["A", "A"]}, {"M1": ["Z"]}, {"M1": ["A", "C"]}, {}):
            with self.assertRaises(ValueError):
                make_plan(s, lambda _: output)


class TeamKernelChecks(OracleChecks):
    solver = staticmethod(team_solver)


class APIChecks(unittest.TestCase):
    solver = staticmethod(reference)
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "test.sqlite3"
        # Explicit QA injection only. Production never uses the oracle.
        self.client = TestClient(create_app(self.path, solver=self.solver))
        self.saved = self.client.post("/api/shift/reset", json={"version": 0}).json()

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_complete_replan_excess_and_restart(self):
        response = self.client.post("/api/shift/complete", json={"version": 1, "point_id": "A", "truck_id": "M1"})
        self.assertEqual(response.status_code, 200)
        shift = response.json()["shift"]
        snapshot = copy.deepcopy(shift["completed"])
        shift["trucks"][0]["time_limit"] = 30
        response = self.client.put("/api/shift", json=shift)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["plan"]["trucks"][0]["planned"], ["D"])
        self.assertEqual(response.json()["plan"]["mass"], 40)
        shift = response.json()["shift"]
        shift["trucks"][0]["mass_limit"] = 25
        shift["points"][0]["mass"] = 1
        response = self.client.put("/api/shift", json=shift)
        self.assertEqual(response.status_code, 200)
        row = response.json()["plan"]["trucks"][0]
        self.assertEqual((row["actual_mass"], row["excess_mass"], row["planned"]), (30, 5, []))
        self.assertEqual(response.json()["shift"]["completed"], snapshot)
        with TestClient(create_app(self.path, solver=self.solver)) as restarted:
            self.assertEqual(restarted.get("/api/shift").json(), response.json())

    def test_explicit_actual_costs_are_validated_and_persisted(self):
        invalid = self.client.post("/api/shift/complete", json={"version":1,"point_id":"A","truck_id":"M1","actual_mass":0})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)
        response = self.client.post("/api/shift/complete", json={"version":1,"point_id":"A","truck_id":"M1","actual_mass":31,"actual_time":16})
        self.assertEqual(response.status_code, 200)
        saved = response.json()
        self.assertEqual((saved["shift"]["completed"][0]["mass"], saved["shift"]["completed"][0]["time"]), (31,16))
        self.assertEqual((saved["plan"]["mass"], saved["plan"]["time"]), (41,26))

    def test_validation_preserves_state(self):
        for field, value in (("id", " "), ("fill", 101), ("fill", -1),
                             ("mass", 0), ("time", -1), ("mass", "30"),
                             ("time", True), ("mass", float("inf")), ("fill", float("nan"))):
            with self.subTest(field=field, value=value):
                body = copy.deepcopy(self.saved["shift"])
                body["points"][0][field] = value
                result = self.client.put("/api/shift", content=json.dumps(body), headers={"Content-Type": "application/json"})
                self.assertEqual(result.status_code, 422)
                self.assertIn("detail", result.json())
                self.assertEqual(self.client.get("/api/shift").json(), self.saved)
        for change in (lambda s: s["points"].append(s["points"][0]),
                       lambda s: s["trucks"][0].update(mass_limit=-1),
                       lambda s: s.update(trucks=[]),
                       lambda s: s.update(completed=[dict(point_id="Z", truck_id="M1", mass=1, time=1, fill=1, sequence=1)])):
            body = copy.deepcopy(self.saved["shift"])
            change(body)
            self.assertEqual(self.client.put("/api/shift", json=body).status_code, 422)
            self.assertEqual(self.client.get("/api/shift").json(), self.saved)

    def test_duplicates_wrong_visit_stale_and_history(self):
        for point, truck in (("C", "M1"), ("A", "M2"), ("Z", "M1")):
            self.assertEqual(self.client.post("/api/shift/complete", json={"version": 1, "point_id": point, "truck_id": truck}).status_code, 409)
        saved = self.client.post("/api/shift/complete", json={"version": 1, "point_id": "A", "truck_id": "M1"}).json()
        self.assertEqual(self.client.post("/api/shift/complete", json={"version": 2, "point_id": "A", "truck_id": "M1"}).status_code, 409)
        self.assertEqual(self.client.put("/api/shift", json=self.saved["shift"]).status_code, 409)
        modified = copy.deepcopy(saved["shift"])
        modified["completed"][0]["mass"] = 1
        self.assertEqual(self.client.put("/api/shift", json=modified).status_code, 409)
        self.assertEqual(self.client.get("/api/shift").json(), saved)
        self.assertEqual(self.client.post("/api/shift/reset", json={"version": 0}).status_code, 409)

    def test_pure_plan_and_fleet_reset(self):
        body = initial("fleet").model_dump()
        response = self.client.post("/api/plan", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["urgent"], 3)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)
        self.assertEqual(self.client.post("/api/shift/reset", json={"version": 1, "mode": "fleet"}).json()["plan"]["mass"], 75)
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_failed_optimizer_preserves_last_state(self):
        with TestClient(create_app(self.path, solver=lambda _: {"M1": ["A", "A"]})) as broken:
            self.assertEqual(broken.put("/api/shift", json=self.saved["shift"]).status_code, 502)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)

    def test_production_missing_core_is_explicit(self):
        with patch("backend.planning.import_module", side_effect=ModuleNotFoundError(name="backend.greenpulse.optimizer")), \
                TestClient(create_app(Path(self.temp.name) / "production.sqlite3")) as production:
            self.assertEqual(production.get("/api/health").status_code, 200)
            self.assertEqual(production.post("/api/plan", json=initial().model_dump()).status_code, 503)
            self.assertFalse(production.get("/api/health").json()["optimizer_ready"])


class RealAPIChecks(APIChecks):
    solver = staticmethod(team_solver)


if __name__ == "__main__":
    unittest.main()

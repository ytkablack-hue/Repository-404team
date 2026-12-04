"""Additional requirement audit: independent route-pair check and failure paths."""
import copy
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import itertools
import json
from pathlib import Path
import random
import sqlite3
import tempfile
from threading import Barrier
import unittest

from fastapi.testclient import TestClient

from backend.api import create_app, initial
from backend.experiment import baseline, exact_metrics
from backend.models import CompletedVisit, Point, Shift, Truck
from backend.planning import make_plan, team_solver
from backend.reference import reference
from backend.storage import Conflict, Store


class ReferenceAudit(unittest.TestCase):
    def test_urgency_dominates_mass_and_deferred_reasons(self):
        shift = initial()
        shift.points = [Point(id="A", name="A", material="paper", fill=85, mass=1, time=1),
                        Point(id="B", name="B", material="paper", fill=0, mass=1000000, time=1)]
        shift.trucks[0].mass_limit = 1000000
        shift.trucks[0].time_limit = 1
        self.assertEqual(reference(shift), {"M1": ["A"]})
        shift = initial()
        for mass, time, reason in ((50, 100, ["mass"]), (100, 35, ["time"]), (50, 35, ["mass", "time"])):
            shift.trucks[0].mass_limit, shift.trucks[0].time_limit = mass, time
            plan = make_plan(shift, lambda _: {"M1": ["A", "B"]})
            deferred = next(p for p in plan["deferred"] if p["point_id"] == "C")
            self.assertEqual(deferred["reasons"]["M1"], reason)
            self.assertEqual(deferred["scope"], "addition_to_current_plan")

    def test_fractional_exact_fit_and_real_excess(self):
        shift = initial()
        shift.points = shift.points[:2]
        for point, amount in zip(shift.points, (.1, .2)):
            point.mass = point.time = amount
        shift.trucks[0].mass_limit = shift.trucks[0].time_limit = .3
        for solve in (reference, team_solver, lambda s: baseline(s, "A"), lambda s: baseline(s, "B")):
            plan = make_plan(shift, solve)
            self.assertEqual(plan["trucks"][0]["planned"], ["A", "B"])
            self.assertEqual((plan["mass"], plan["time"]), (.3, .3))
            self.assertEqual(plan["trucks"][0]["remaining_mass"], 0)
        shift.trucks[0].mass_limit = .29999999999999993
        with self.assertRaises(ValueError):
            make_plan(shift, lambda _: {"M1": ["A", "B"]})
        self.assertEqual(reference(shift), {"M1": ["B"]})

    def test_oracle_against_independently_combined_feasible_routes(self):
        # Different enumeration: build each truck's feasible subsets first,
        # then combine disjoint routes. No use of make_plan/core scoring.
        rng = random.Random(404)
        for case in range(160):
            count = rng.randrange(7)
            points = [Point(id=chr(65+i), name="test", material="test", fill=rng.choice([0, 84.99, 85, 100]),
                            mass=rng.randrange(1, 10), time=rng.randrange(1, 10)) for i in range(count)]
            trucks = [Truck(id=f"M{i+1}", mass_limit=rng.randrange(16), time_limit=rng.randrange(16))
                      for i in range(1 + case % 2)]
            completed = []
            if points and case % 3 == 0:
                completed = [CompletedVisit(point_id=points[0].id, truck_id=trucks[0].id,
                                            mass=points[0].mass, time=points[0].time,
                                            fill=points[0].fill, sequence=1)]
                # Current readings must not replace completed snapshots.
                points[0].mass, points[0].time, points[0].fill = 1, 1, 0
            shift = Shift(points=points, trucks=trucks, completed=completed)
            free = [p for p in points if not any(v.point_id == p.id for v in completed)]
            route_sets = []
            for truck in trucks:
                actual = [v for v in completed if v.truck_id == truck.id]
                routes = []
                for size in range(len(free)+1):
                    for subset in itertools.combinations(free, size):
                        if not subset or (sum(p.mass for p in subset)+sum(v.mass for v in actual) <= truck.mass_limit
                                          and sum(p.time for p in subset)+sum(v.time for v in actual) <= truck.time_limit):
                            routes.append(subset)
                route_sets.append(routes)
            possibilities = []
            for pair in itertools.product(*route_sets):
                selected = [p for route in pair for p in route]
                ids = sorted(p.id for p in selected)
                if len(ids) != len(set(ids)):
                    continue
                objective = (sum(p.fill >= 85 for p in selected), sum(p.mass for p in selected), -sum(p.time for p in selected))
                possibilities.append((objective, tuple(ids)))
            best = max(score for score, _ in possibilities)
            result = reference(shift)
            ids = [pid for route in result.values() for pid in route]
            self.assertEqual(len(ids), len(set(ids)), case)
            selected = [p for p in free if p.id in ids]
            actual = (sum(p.fill >= 85 for p in selected), sum(p.mass for p in selected), -sum(p.time for p in selected))
            self.assertEqual(actual, best, case)
            if len(trucks) == 1:
                self.assertEqual(tuple(sorted(ids)), min(ids for score, ids in possibilities if score == best), case)
            make_plan(shift, reference)  # separately enforce assignment feasibility
            kernel = team_solver(shift)
            make_plan(shift, lambda _: kernel)
            self.assertEqual(exact_metrics(shift, kernel), exact_metrics(shift, result), case)

    def test_zero_empty_all_done_and_one_truck_overrun(self):
        shift = initial("fleet")
        shift.completed = [CompletedVisit(point_id="A", truck_id="M1", mass=30, time=15, fill=90, sequence=1)]
        shift.trucks[0].mass_limit = 0
        shift.trucks[0].time_limit = 0
        plan = make_plan(shift, reference)
        self.assertEqual(plan["trucks"][0]["planned"], [])
        self.assertEqual((plan["trucks"][0]["excess_mass"], plan["trucks"][0]["excess_time"]), (30, 15))
        self.assertEqual(plan["trucks"][1]["planned"], ["B", "C"])
        shift = initial()
        shift.points = []
        self.assertEqual(reference(shift), {"M1": []})
        self.assertEqual(make_plan(shift, reference)["mass"], 0)
        shift = initial()
        shift.completed = [CompletedVisit(point_id=p.id, truck_id="M1", mass=p.mass, time=p.time,
                                          fill=p.fill, sequence=i+1) for i, p in enumerate(shift.points)]
        self.assertEqual(reference(shift), {"M1": []})
        self.assertEqual(make_plan(shift, reference)["urgent"], 3)
        shift = initial()
        shift.trucks[0].mass_limit = shift.trucks[0].time_limit = 0
        self.assertEqual(reference(shift), {"M1": []})

    def test_fleet_duplicate_wrong_truck_and_solver_mutation(self):
        shift = initial("fleet")
        for invalid in ({"M1": ["A"], "M2": ["A"]}, {"M1": ["B", "C"], "M2": []},
                        {"M1": [], "M2": "A"}, {"M1": [], "M2": [None]}):
            with self.assertRaises(ValueError):
                make_plan(shift, lambda _: invalid)
        original = shift.model_dump()

        def mutating_solver(received):
            received.points[0].mass = 1
            received.completed.clear()
            return {"M1": ["A"], "M2": ["B", "C"]}

        self.assertEqual(make_plan(shift, mutating_solver)["mass"], 75)
        self.assertEqual(shift.model_dump(), original)

    def test_oracle_rejects_too_large_qa_input(self):
        shift = initial()
        shift.points = [shift.points[0].model_copy(update={"id": str(i)}) for i in range(11)]
        with self.assertRaisesRegex(ValueError, "at most 10"):
            reference(shift)


class ErrorAndStorageAudit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "audit.sqlite3"
        self.client = TestClient(create_app(self.path, reference))
        response = self.client.post("/api/shift/reset", json={"version": 0})
        self.assertEqual(response.status_code, 200)
        self.saved = response.json()

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_all_structural_validation_and_malformed_json(self):
        def snapshot():
            return dict(point_id="A", truck_id="M1", mass=30, time=15, fill=90, sequence=1)

        invalid = []
        for field, value in (("mass", -1), ("time", 0), ("fill", 101), ("sequence", 0),
                             ("sequence", True), ("truck_id", "missing")):
            visit = snapshot()
            visit[field] = value
            body = copy.deepcopy(self.saved["shift"])
            body["completed"] = [visit]
            invalid.append(body)
        for field, value in (("points", None), ("trucks", []), ("trucks", self.saved["shift"]["trucks"]*2),
                             ("trucks", self.saved["shift"]["trucks"]*3), ("version", -1), ("version", True)):
            body = copy.deepcopy(self.saved["shift"])
            body[field] = value
            invalid.append(body)
        body = copy.deepcopy(self.saved["shift"])
        body["completed"] = [snapshot(), snapshot()]
        invalid.append(body)
        body = copy.deepcopy(self.saved["shift"])
        body["unexpected"] = 1
        invalid.append(body)
        body = copy.deepcopy(self.saved["shift"])
        body["points"][0]["mass"] = body["points"][1]["mass"] = 1e308
        invalid.append(body)
        for body in invalid:
            response = self.client.put("/api/shift", json=body)
            self.assertEqual(response.status_code, 422, body)
            self.assertTrue(response.json()["detail"])
            self.assertEqual(self.client.get("/api/shift").json(), self.saved)
        response = self.client.put("/api/shift", content="{", headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)

    def test_solver_exception_and_stale_version_before_solver(self):
        def failure(_):
            raise RuntimeError("simulated core failure")

        with TestClient(create_app(self.path, failure)) as broken:
            self.assertEqual(broken.put("/api/shift", json=self.saved["shift"]).status_code, 502)
            self.assertEqual(broken.post("/api/shift/reset", json={"version": 0}).status_code, 409)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)

    def test_snapshot_fill_time_immutable_and_completed_point_cannot_be_removed(self):
        done = self.client.post("/api/shift/complete", json={"version": 1, "point_id": "A", "truck_id": "M1"}).json()
        body = copy.deepcopy(done["shift"])
        body["points"][0].update(fill=0, mass=1, time=1)
        body["trucks"][0].update(time_limit=10)
        response = self.client.put("/api/shift", json=body)
        self.assertEqual(response.status_code, 200)
        saved = response.json()
        self.assertEqual(saved["shift"]["completed"], done["shift"]["completed"])
        self.assertEqual((saved["plan"]["urgent"], saved["plan"]["mass"], saved["plan"]["time"]), (1, 30, 15))
        self.assertEqual(saved["plan"]["trucks"][0]["excess_time"], 5)
        body = copy.deepcopy(saved["shift"])
        body["points"] = body["points"][1:]
        self.assertEqual(self.client.put("/api/shift", json=body).status_code, 422)
        self.assertEqual(self.client.get("/api/shift").json(), saved)

    def test_sqlite_write_error_rolls_back_and_returns_503(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER reject_write AFTER INSERT ON shift BEGIN SELECT RAISE(ABORT, 'simulated full disk'); END")
        response = self.client.put("/api/shift", json=self.saved["shift"])
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get("/api/shift").json(), self.saved)

    def test_concurrent_cas_exactly_one_success(self):
        barrier = Barrier(2)

        def update(_):
            store = Store(self.path)
            barrier.wait(timeout=5)
            try:
                return store.write(1, copy.deepcopy(self.saved))["shift"]["version"]
            except Conflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(update, range(2)))
        self.assertCountEqual(outcomes, [2, "conflict"])
        self.assertEqual(Store(self.path).read()["shift"]["version"], 2)

    def test_serialization_error_rolls_back_revision(self):
        payload = copy.deepcopy(self.saved)
        payload["plan"]["mass"] = float("nan")
        with self.assertRaises(ValueError):
            Store(self.path).write(1, payload)
        self.assertEqual(Store(self.path).read(), self.saved)

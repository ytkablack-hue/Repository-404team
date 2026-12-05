"""Контрольные прогоны кейса через HTTP, человекочитаемые причины и генератор случайной смены."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.team_api import create_team_app


class ControlRunChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_team_app(Path(self.temp.name) / "main.sqlite3"))
        self.demo = {"X-GreenPulse-Workspace": "demo"}

    def tearDown(self):
        self.client.close(); self.temp.cleanup()

    def test_all_official_control_runs_pass(self):
        before = self.client.get("/api/snapshot").json()
        r = self.client.get("/api/control-runs")
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(data["passed"], data["total"])
        self.assertEqual({row["id"] for row in data["rows"]},
                         {"КП-1", "КП-2", "КП-3", "КП-4а", "КП-4б", "СР-1", "СР-2", "ДМ-1", "ДМ-2"})
        self.assertEqual(before, self.client.get("/api/snapshot").json(), "control runs must not change the shift")

    def test_reasons_are_human_readable(self):
        plan = self.client.post("/api/demo/load/2").json()
        self.assertIn("D", plan["rejection_text"])
        self.assertTrue(all("масса" in t or "время" in t for t in plan["rejection_text"]["D"]))
        self.assertIn("V1", plan["limits"])

    def test_random_shift_is_reproducible(self):
        a = self.client.post("/api/demo/random", json=dict(points=10, vehicles=3, seed=7)).json()
        b = self.client.post("/api/demo/random", json=dict(points=10, vehicles=3, seed=7)).json()
        self.assertEqual(a["assignments"], b["assignments"])
        self.assertEqual(len(self.client.get("/api/points", headers=self.demo).json()), 10)
        self.assertEqual(a["model"], "exact")
        big = self.client.post("/api/demo/random", json=dict(points=60, vehicles=5, seed=1)).json()
        self.assertIn(big["model"], {"nn_v2", "heuristic", "exact"})


if __name__ == "__main__":
    unittest.main()

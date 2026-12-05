"""Выбор метода расчёта из интерфейса: auto / exact / nn / heuristic."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.team_api import create_team_app


class SolverChoiceChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_team_app(Path(self.temp.name) / "main.sqlite3"))
        self.demo = {"X-GreenPulse-Workspace": "demo"}

    def tearDown(self):
        self.client.close(); self.temp.cleanup()

    def put(self, solver, headers=None):
        return self.client.put("/api/solver", json={"solver": solver}, headers=headers or {})

    def test_default_is_auto_and_exact(self):
        plan = self.client.get("/api/plan").json()
        self.assertEqual(plan["solver"], "auto")
        self.assertEqual(plan["model"], "exact")

    def test_each_choice_is_used_and_kept_after_edits(self):
        r = self.put("heuristic")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["solver"], r.json()["model"]), ("heuristic", "heuristic"))
        self.assertFalse(r.json()["optimal_guaranteed"])
        # следующий пересчёт (любое изменение смены) идёт тем же методом
        again = self.client.post("/api/optimize").json()
        self.assertEqual((again["solver"], again["model"]), ("heuristic", "heuristic"))
        exact = self.put("exact").json()
        self.assertEqual((exact["model"], exact["optimal_guaranteed"]), ("exact", True))
        self.assertIn("выбрана вручную", exact["model_reason"])
        nn = self.put("nn").json()
        self.assertIn(nn["model"], {"nn_v2", "heuristic"})  # без PyTorch честно падает на эвристику
        auto = self.put("auto").json()
        self.assertEqual((auto["solver"], auto["model"]), ("auto", "exact"))

    def test_unknown_solver_rejected_and_workspaces_separate(self):
        self.assertEqual(self.put("magic").status_code, 422)
        self.client.post("/api/demo/load/2", headers=self.demo)
        self.assertEqual(self.put("heuristic", self.demo).json()["solver"], "heuristic")
        self.assertEqual(self.client.get("/api/plan").json()["solver"], "auto")


if __name__ == "__main__":
    unittest.main()

import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backend.experiment import baseline, exact_metrics, make_plan, metrics, run, scenarios
from backend.reference import reference


class ExperimentChecks(unittest.TestCase):
    def test_failed_mode_is_recorded_without_losing_other_results(self):
        from backend.api import initial
        # One isolated harness unit test, not a real C experiment; files are temporary.
        shift = initial("fleet")
        with tempfile.TemporaryDirectory() as temp, \
                patch("backend.experiment.scenarios", return_value=iter([("unit-test", shift)])), \
                patch("backend.experiment.controls", return_value={"status": "unit-test"}), \
                patch("backend.experiment.team_solver", side_effect=RuntimeError("test core failure")):
            _, _, rows = run(output=temp)
            self.assertEqual(len(rows), 3)
            self.assertEqual([r["errors"] for r in rows], [0, 1, 1])
            self.assertEqual(rows[2]["violations"], 0)
            self.assertIn("test core failure", rows[2]["error"])
            summary = json.loads((Path(temp)/"summary.json").read_text())
            self.assertEqual(summary["C"], {"optimal": 0, "violations": 0, "errors": 1})

    def test_objective_comparison_does_not_round_away_a_difference(self):
        from backend.api import initial
        shift = initial()
        shift.points = shift.points[:2]
        shift.points[0].mass = shift.points[0].time = 1e16
        shift.points[1].mass = shift.points[1].time = .1
        shift.points[1].fill = 0
        shift.trucks[0].mass_limit = shift.trucks[0].time_limit = 1e16+2
        optimal, inferior = {"M1": ["A", "B"]}, {"M1": ["A"]}
        self.assertEqual(metrics(make_plan(shift, lambda _: optimal)), metrics(make_plan(shift, lambda _: inferior)))
        self.assertNotEqual(exact_metrics(shift, optimal), exact_metrics(shift, inferior))

    def test_independent_reference_has_no_core_import(self):
        tree = ast.parse(Path("backend/reference.py").read_text(encoding="utf-8"))
        modules = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        modules += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertEqual(set(modules), {"itertools", "json", "sys", "fractions", "models"})

    def test_twelve_scenarios_and_prepared_artifacts(self):
        cases = list(scenarios())
        self.assertEqual(len(cases), 12)
        for name, shift in cases:
            self.assertTrue(5 <= len(shift.points) <= 8)
            for mode in "AB":
                make_plan(shift, lambda s: baseline(s, mode))
            if name.endswith("completed_time_minus_5"):
                self.assertEqual(len(shift.completed), 1)
        with tempfile.TemporaryDirectory() as temp:
            inputs, expected, results = run(prepare=True, output=temp)
            self.assertEqual((len(inputs), len(expected), len(results)), (12, 12, 0))
            self.assertFalse((Path(temp) / "results.json").exists())
            controls = json.loads((Path(temp) / "controls-reference.json").read_text())
            self.assertEqual(controls["status"], "reference_preparation")
            self.assertEqual(len(controls["single"]), 2)
            self.assertNotIn("C", controls["single"][0]["plans"])

    def test_completion_uses_initial_solver_visit_order(self):
        chosen = []

        def supplied(shift):
            assignments = reference(shift)
            for ids in assignments.values():
                ids.reverse()
            chosen.append(next((t.id, assignments[t.id][0]) for t in shift.trucks if assignments[t.id]))
            return assignments

        completed = [s.completed[0] for n, s in scenarios(supplied) if n.endswith("completed_time_minus_5")]
        self.assertEqual([(v.truck_id, v.point_id) for v in completed], chosen)

    def test_sequential_loss_and_single_baseline(self):
        shift = next(s for n, s in scenarios() if n == "exact_sequential_loss/initial")
        sequential = make_plan(shift, lambda s: baseline(s, "B"))
        optimal = make_plan(shift, reference)
        self.assertEqual(metrics(sequential), [3, 15, 15])
        self.assertEqual(metrics(optimal), [3, 16, 16])
        from backend.api import initial
        single = initial()
        for limit, base, best in ((45, [1, 40, 25], [2, 45, 35]), (50, [2, 50, 35], [2, 50, 35])):
            single.trucks[0].mass_limit = limit
            self.assertEqual(metrics(make_plan(single, lambda s: baseline(s, "A"))), base)
            self.assertEqual(metrics(make_plan(single, reference)), best)

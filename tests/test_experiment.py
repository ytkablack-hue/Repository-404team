import ast
import json
from pathlib import Path
import tempfile
import unittest

from backend.experiment import baseline, make_plan, metrics, run, scenarios
from backend.reference import reference


class ExperimentChecks(unittest.TestCase):
    def test_independent_reference_has_no_core_import(self):
        tree = ast.parse(Path("backend/reference.py").read_text(encoding="utf-8"))
        modules = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        modules += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertEqual(set(modules), {"itertools", "json", "sys", "models"})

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

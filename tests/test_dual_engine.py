"""四组对照的隔离、失败处理及可重复性回归。"""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from core.fixtures import CASES
from engines import GROUPS, run_case
from evaluation import benchmark
from evaluation.checks import check_case

ROOT = Path(__file__).resolve().parents[1]


class DualEngineTest(unittest.TestCase):
    def test_native_runs_without_site_packages(self):
        proc = subprocess.run(
            [sys.executable, "-S", "-X", "utf8", "main.py", "--engine", "native"],
            cwd=ROOT, check=True, capture_output=True, encoding="utf-8")
        results = json.loads(proc.stdout)
        self.assertEqual(list(CASES), [r["case"] for r in results])
        self.assertTrue(all(not r["problems"] for r in results))

    def test_no_implicit_fallback(self):
        with self.assertRaises(ValueError):
            run_case("data-suspect", "auto", engine="native")

    def test_repeat_and_workflow_parity(self):
        data = benchmark.compare(2)
        self.assertEqual(len(GROUPS)*len(CASES), len(data["rows"]))
        for row in data["rows"]:
            with self.subTest(group=row["group"], case=row["case"]):
                self.assertFalse(row["problems"], row["problems"])
                self.assertIn("draft", row["state"])
                self.assertEqual(2, len(row["elapsedMs"]))
        for item in benchmark.aggregate(data):
            self.assertEqual((6, 4, 2), (item["passed"], item["completed"], item["blocked"]))

    def test_missing_none_is_a_parity_failure(self):
        self.assertEqual(["draft"], benchmark.mismatches({"draft": None}, {}))

    def test_auto_preserves_requested_mode(self):
        state = run_case("evidence-insufficient", "auto")
        self.assertEqual(("auto", "agent", 1),
                         (state["requestedMode"], state["mode"], state["handoffs"]))
        self.assertEqual("NEEDS_HUMAN", state["stopReason"])
        state["stopReason"] = "UNEXPECTED_FAILURE"
        self.assertTrue(check_case(state, state["case"]))

    def test_no_progress_on_timeout(self):
        for engine, mode in GROUPS.values():
            with self.subTest(engine=engine, mode=mode):
                state = run_case("model-timeout", mode, engine=engine)
                self.assertNotIn(3, state["completedSteps"])
                self.assertFalse(state["decisions"])
                self.assertEqual("MODEL_TIMEOUT", state["stopReason"])

    def test_stale_capture_is_the_same_fault_in_every_group(self):
        for engine, mode in GROUPS.values():
            state = run_case("stale-attempt", mode, engine=engine)
            self.assertEqual(["capture_network", "capture_network"],
                             [t["name"] for t in state["toolCalls"]])
            self.assertEqual(["rejected", "ok"], [t["status"] for t in state["toolCalls"]])

    def test_zero_budget_never_executes_tools(self):
        for engine, mode in GROUPS.values():
            state = run_case("data-suspect", mode, engine=engine, budget=0)
            self.assertEqual("BLOCKED", state["status"])
            self.assertEqual([], state["observations"])

    def test_divergent_engine_is_reported(self):
        def drift(case, mode, **kwargs):
            state = run_case(case, mode, **kwargs)
            if kwargs["engine"] == "native":
                state.pop("draft")
            return state

        with patch.object(benchmark, "run_case", side_effect=drift):
            data = benchmark.compare(1)
        self.assertEqual([0, 0, 6, 6], [s["passed"] for s in benchmark.aggregate(data)])
        self.assertIn("FAIL", benchmark.render(data))


if __name__ == "__main__":
    unittest.main()

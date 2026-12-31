"""工作台只读场景、补采与预算约束。"""
import unittest

from core.contract import Rejected, validate_call
from engines import run_case
from workbench import Workbench


class WorkbenchTest(unittest.TestCase):
    def setUp(self):
        self.app = Workbench()

    def test_full_code_evidence(self):
        result = run_case("code-suspect", "agent")
        self.assertEqual("COMPLETED", result["status"])
        self.assertEqual([3, 4, 5, 6, 7], result["completedSteps"])
        self.assertEqual(["planned"], [e["event"] for e in result["trace"] if e["node"] == "plan"])
        self.assertEqual(4, sum(e["event"] == "verified" for e in result["trace"]))
        self.assertEqual(128, result["observations"][-1]["source"]["line"])

    def test_unverified_sha_rejected(self):
        state = run_case("data-suspect", "agent")
        with self.assertRaises(Rejected) as ex:
            validate_call(state, {"type": "tool", "name": "locate_code",
                                  "args": {"routeId": "E01", "sha": "E01"}})
        self.assertEqual("UNVERIFIED_VERSION", ex.exception.code)

    def test_budget_exhaustion_never_delivers(self):
        for budget in (1, 2, 3):
            state = run_case("code-suspect", "agent", budget=budget)
            self.assertEqual("BLOCKED", state["status"])
            self.assertEqual(budget, len(state["observations"]))
            self.assertNotIn(7, state["completedSteps"])

    def test_resume_is_bound_to_server_run(self):
        for group in ("C", "D"):
            first = self.app.execute({"case": "evidence-insufficient", "group": group, "budget": 5})
            before = first["state"]
            self.assertEqual("NEEDS_HUMAN", before["stopReason"])
            args = {"runId": before["runId"]}
            with self.assertRaises(ValueError):
                self.app.resume(dict(args, state={"budgetCalls": 99}))
            after = self.app.resume(args)["state"]
            self.assertEqual("DATA_SUSPECTED", after["diagnosisType"])
            self.assertEqual("COMPLETED", after["status"])
            self.assertEqual(before["trace"], after["trace"][:len(before["trace"])])
            self.assertEqual(2, after["budgetCalls"])
            self.assertEqual(["capture_network", "find_trace", "read_logs"],
                             [o["tool"] for o in after["observations"]])
            with self.assertRaises(ValueError):
                self.app.resume(args)
        self.assertEqual(2, len(self.app.snapshot()["history"]))

    def test_invalid_options(self):
        for item in ({"budget": True}, {"budget": 0}, {"budget": 25}, {"case": "../../config"},
                     {"group": "online"}, {"url": "external"}):
            with self.assertRaises(ValueError):
                self.app.execute(dict({"case": "code-suspect", "budget": 12, "group": "C"}, **item))
        self.assertEqual([], self.app.snapshot()["history"])

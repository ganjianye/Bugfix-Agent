"""B2 对照实验的离线回归：一组合成输入、三个执行入口、同样的行为断言。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from core import authority, contract, executor
from core.fixtures import CASES
from core.nodes import copy_state, initial_state
from exp.langgraph_router.runner import MODES, check_case, run_case


class RouterExperimentTest(unittest.TestCase):
    def test_shared_assertions_across_entries(self):
        """同一组案例在 workflow / agent / auto 上必须满足同一套断言。"""
        for case in CASES:
            for mode in MODES:
                with self.subTest(case=case, mode=mode):
                    result = run_case(case, mode)
                    self.assertEqual([], check_case(result, case))

    def test_authority_comes_from_mainline(self):
        """业务校验与状态转换必须复用主线 tools/run_state.py。"""
        self.assertTrue(contract.rs.__file__.replace("\\", "/").endswith(
            "tools/run_state.py"))
        self.assertTrue(callable(contract.rs.complete_step))
        self.assertTrue(callable(contract.rs.diagnosis_fields))

    def test_unknown_tool_rejected(self):
        state = copy_state(initial_state("data-suspect", "agent"))
        authority.new_attempt(state)
        outcome = executor.execute_action(
            state, {"type": "tool", "name": "delete_production", "args": {}}, "decide")
        self.assertEqual("rejected", outcome)
        self.assertIn("UNKNOWN_TOOL", [r["code"] for r in state["rejections"]])

    def test_stale_attempt_cannot_submit(self):
        state = copy_state(initial_state("data-suspect", "agent"))
        authority.new_attempt(state)
        action = {"type": "tool", "name": "capture_network",
                  "args": {"runId": state["runId"], "group": "ALL"},
                  "attempt": "att-000"}
        with self.assertRaises(contract.Rejected) as ctx:
            contract.validate_call(state, action)
        self.assertEqual("STALE_ATTEMPT", ctx.exception.code)

    def test_budget_is_bounded(self):
        """预算耗尽后必须收敛到终态，不能无限循环。"""
        result = run_case("data-suspect", "agent", budget=1)
        self.assertTrue(result["status"] == "COMPLETED" or result.get("stopReason"))
        self.assertGreaterEqual(result["budgetCalls"], 0)

    def test_handoff_only_in_auto(self):
        workflow = run_case("evidence-insufficient", "workflow")
        auto = run_case("evidence-insufficient", "auto")
        self.assertEqual(0, workflow["handoffs"])
        self.assertEqual(1, auto["handoffs"])
        self.assertEqual("agent", auto["mode"])

    def test_no_fabricated_evidence(self):
        for case in CASES:
            for mode in MODES:
                with self.subTest(case=case, mode=mode):
                    result = run_case(case, mode)
                    registered = set()
                    for obs in result.get("observations", []):
                        registered.update(obs["evidence"])
                    for decision in result.get("decisions", []):
                        for ref in decision["evidenceIds"]:
                            self.assertIn(ref, registered | set(result["evidenceIds"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Offline acceptance for run_state.py. Each CLI invocation is a fresh process."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "tools" / "run_state.py"
CODE, DATA, UNCLEAR = "CODE_SUSPECTED", "DATA_SUSPECTED", "UNCLEAR"


class RunStateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bugfix-state-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cli = self.root / "tools" / "run_state.py"
        self.cli.parent.mkdir()
        shutil.copyfile(SOURCE, self.cli)
        self.ticket = self.root / "输入" / "tickets" / "DEMO-001.json"
        self.ticket.parent.mkdir(parents=True)
        self.ticket.write_text(json.dumps({
            "ticket": "DEMO-001", "env": "DEMO", "accountRef": "mock-viewer",
            "steps": ["打开模拟页面"], "actual": "禁用", "expected": "可用",
        }, ensure_ascii=False), encoding="utf-8-sig")
        self.initial = self.call("init", self.ticket)
        self.run = self.initial["run"]
        self.folder = Path(self.initial["directory"])
        self.assertRegex(self.initial["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(
            self.folder,
            self.root / "运行产物" / self.initial["date"] / "DEMO-001" / self.initial["runId"],
        )
        self.assertEqual(self.run, self.initial["date"] + "/DEMO-001/" + self.initial["runId"])
        self.state_path = self.folder / "run.md"

    def command(self, *args):
        return [sys.executable, "-I", "-X", "utf8", str(self.cli), *map(str, args)]

    def call(self, *args, error=None):
        result = subprocess.run(self.command(*args), cwd=self.root, capture_output=True,
                                encoding="utf-8", timeout=20)
        if error is not None:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def module(self):
        spec = importlib.util.spec_from_file_location("isolated_run_state", self.cli)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def begin(self, step, run=None):
        return self.call("begin", run or self.run, "--step", step)

    def draft(self, state, text="模拟步骤产物"):
        file = Path(state["directory"]) / state["draft"]
        file.write_text(text, encoding="utf-8")
        return file

    def done(self, state, *args, **kwargs):
        return self.call("done", state["run"], "--attempt", state["attempt"], *args, **kwargs)

    def finish(self, step, *args):
        state = self.begin(step)
        self.draft(state)
        return self.done(state, *args)

    def step3(self, kind, reproduction="REPRODUCED"):
        self.finish(2)
        return self.finish(3, "--reproduction", reproduction,
                           "--diagnosis", kind, "--reason", "模拟对照差异")

    def test_new_run_uses_date_folder(self):
        run_id = self.initial["runId"]
        self.assertEqual(
            self.initial["date"],
            "{0}-{1}-{2}".format(run_id[:4], run_id[4:6], run_id[6:8]),
        )
        self.assertTrue(self.state_path.is_file())

    def test_short_run_reference_locates_date_folder(self):
        short = "DEMO-001/" + self.initial["runId"]
        self.assertEqual(self.call("status", short), self.initial)

    def test_date_must_match_run_id(self):
        wrong = "1999-01-01/DEMO-001/" + self.initial["runId"]
        self.call("status", wrong, error="日期目录")

    def test_legacy_flat_folder_stays_and_is_readable(self):
        legacy = self.root / "运行产物" / "DEMO-001" / "20261201T000000Z-aaaaaaaaaaaa"
        legacy.mkdir(parents=True)
        state = self.module().parse_state_text(self.state_path.read_text(encoding="utf-8"))
        state["runId"] = legacy.name
        (legacy / "run.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        items = [item["run"] for item in self.call("list", "DEMO-001")]
        self.assertIn("DEMO-001/" + legacy.name, items)
        self.assertIn(self.run, items)
        old = self.call("status", "DEMO-001/" + legacy.name)
        self.assertEqual(old["run"], "DEMO-001/" + legacy.name)
        self.assertEqual(Path(old["directory"]), legacy)
        self.assertTrue((legacy / "run.md").is_file())
        self.assertEqual(len(self.call("list", "DEMO-001")), 2)

    def test_resume_in_new_process(self):
        self.assertEqual((self.initial["currentStep"], self.initial["completedSteps"]), (2, [1]))
        s = self.begin(2)
        draft = self.draft(s, "未写完的草稿")
        index = self.call("list", "DEMO-001")
        self.assertEqual([item["run"] for item in index], [self.run])
        recovered = self.call("status", index[0]["run"])
        self.assertEqual(recovered, s)
        self.assertEqual(draft.read_text(encoding="utf-8"), "未写完的草稿")
        self.assertEqual(self.done(recovered)["currentStep"], 3)

    def test_recapture_rejects_stale_attempt(self):
        self.finish(2)
        first = self.begin(3)
        old = self.draft(first, "首次抓包")
        paused = self.call("block", self.run, "--attempt", first["attempt"],
                           "--recapture", "--missing", "requestId", "requestTime")
        self.assertEqual(paused["status"], "NEEDS_RECAPTURE")
        second = self.call("retry", self.run, "--attempt", first["attempt"])
        self.assertNotEqual(second["attempt"], first["attempt"])
        self.assertEqual(second["attemptCount"]["3"], 2)
        self.assertEqual(second["missingEvidence"], ["requestId", "requestTime"])
        self.draft(second, "补采记录")
        self.done(first, "--reproduction", "REPRODUCED", error="失效")
        self.assertEqual(self.call("status", self.run), second)
        result = self.done(second, "--reproduction", "REPRODUCED", "--diagnosis", CODE,
                           "--reason", "模拟复现")
        self.assertEqual(result["artifacts"]["3"]["path"], second["draft"])
        self.assertEqual(result["missingEvidence"], [])
        self.assertEqual(old.read_text(encoding="utf-8"), "首次抓包")

    def test_same_ticket_independent_runs(self):
        other = self.call("init", self.ticket)
        self.assertNotEqual(other["run"], self.run)
        a, b = self.begin(2), self.begin(2, other["run"])
        first, second = self.draft(a, "甲"), self.draft(b, "乙")
        self.assertNotEqual(first, second)
        self.call("done", self.run, "--attempt", b["attempt"], error="失效")
        self.done(a)
        self.assertEqual(self.call("status", other["run"]), b)
        self.assertEqual(second.read_text(encoding="utf-8"), "乙")
        self.assertEqual(len(self.call("list", "DEMO-001")), 2)

    def test_input_and_artifact_integrity(self):
        s = self.begin(2)
        art = self.draft(s)
        saved = self.done(s)
        original = self.ticket.read_bytes()
        previous = self.state_path.read_bytes()
        self.ticket.write_bytes(original + b" ")
        self.call("status", self.run, error="原始工单已变化")
        self.ticket.write_bytes(original)
        self.assertEqual(self.call("status", self.run), saved)
        art.write_text("已变更", encoding="utf-8")
        self.call("begin", self.run, "--step", 3, error="证据缺失或变化")
        art.unlink()
        self.call("status", self.run, error="证据缺失或变化")
        self.assertEqual(previous, self.state_path.read_bytes())

    def test_report_from_blocked_step(self):
        self.finish(2)
        s = self.begin(3)
        self.call("report", self.run, "--attempt", s["attempt"], error="暂停状态")
        self.call("block", self.run, "--attempt", s["attempt"], "--missing", "requestTime")
        report = self.call("report", self.run, "--attempt", s["attempt"])
        self.assertEqual(report["currentStep"], 7)
        self.assertEqual(report["skippedSteps"], [3, 4, 5, 6])
        final = self.finish(7)
        self.assertEqual(final["completedSteps"], [1, 2, 7])
        self.assertEqual(final["status"], "COMPLETED")
        self.assertEqual(final["earlyReport"]["missingEvidence"], ["requestTime"])
        self.assertEqual(final["reproduction"], "UNKNOWN")
        self.assertEqual(set(final["artifacts"]), {"2", "7"})
        self.call("begin", self.run, "--step", 7, error="已结束")

    def test_invalid_step_empty_and_duplicate_submission(self):
        self.call("begin", self.run, "--step", 4, error="步骤或状态不符")
        s = self.begin(2)
        self.done(s, error="请先")
        self.draft(s, "  \n")
        self.done(s, error="不可为空")
        self.draft(s)
        self.done(s, "--reproduction", "PARTIAL", error="仅第 3 步")
        self.done(s)
        self.done(s, error="失效")

    def test_fail_retry_interrupted(self):
        s = self.begin(2)
        self.call("retry", self.run, "--attempt", s["attempt"], error="仅暂停")
        again = self.call("retry", self.run, "--attempt", s["attempt"], "--interrupted")
        self.assertNotEqual(s["attempt"], again["attempt"])
        failed = self.call("fail", self.run, "--attempt", again["attempt"], "--missing", "offline")
        self.assertEqual(failed["status"], "FAILED")
        latest = self.call("retry", self.run, "--attempt", again["attempt"])
        self.assertEqual(latest["attemptCount"]["2"], 3)
        self.draft(latest)
        self.assertEqual(self.done(latest)["missingEvidence"], [])

    def test_data_routes_directly_to_report(self):
        state = self.step3(DATA, "PARTIAL")
        self.assertEqual((state["status"], state["currentStep"]), ("READY", 7))
        self.assertEqual(state["diagnosisType"], DATA)
        self.assertEqual(state["diagnosisReason"], "模拟对照差异")
        self.assertEqual(state["skippedSteps"], [4, 5, 6])
        self.assertEqual(state["earlyReport"]["reason"], DATA)
        self.assertIn("3", state["artifacts"])
        self.assertIsNone(state["attempt"])
        self.call("begin", self.run, "--step", 4, error="步骤或状态不符")
        final = self.finish(7)
        self.assertEqual(final["completedSteps"], [1, 2, 3, 7])
        self.assertEqual(final["reproduction"], "PARTIAL")
        self.assertEqual(self.call("status", self.run), final)

    def test_code_completes_full_path(self):
        s = self.step3(CODE)
        self.assertEqual(s["currentStep"], 4)
        for n in range(4, 8):
            s = self.finish(n)
        self.assertEqual(s["completedSteps"], list(range(1, 8)))
        self.assertEqual(s["skippedSteps"], [])
        self.assertIsNone(s["earlyReport"])
        self.assertEqual(s["diagnosisType"], CODE)
        self.assertEqual(s["status"], "COMPLETED")

    def test_unclear_requires_log_then_can_reclassify(self):
        self.assertEqual(self.step3(UNCLEAR)["currentStep"], 4)
        s = self.begin(4)
        self.draft(s)
        self.done(s, error="重新分流")
        out = self.done(s, "--diagnosis", DATA, "--reason", "对照支持数据原因")
        self.assertEqual(out["skippedSteps"], [5, 6])
        self.assertEqual(out["diagnosisType"], DATA)
        self.assertEqual(out["artifacts"]["3"]["diagnosisType"], UNCLEAR)
        self.assertEqual(out["currentStep"], 7)

    def test_unclear_after_logs(self):
        self.step3(UNCLEAR)
        out = self.finish(4, "--diagnosis", UNCLEAR, "--reason", "证据无法区分")
        self.assertEqual(out["currentStep"], 7)
        self.assertEqual(out["diagnosisType"], UNCLEAR)
        self.assertEqual(out["earlyReport"]["reason"], UNCLEAR)
        self.assertEqual(out["completedSteps"], [1, 2, 3, 4])

    def test_unclear_to_code(self):
        self.step3(UNCLEAR)
        out = self.finish(4, "--diagnosis", CODE, "--reason", "日志显示字段转换异常")
        self.assertEqual(out["currentStep"], 5)
        self.assertEqual(out["diagnosisType"], CODE)
        self.assertEqual(out["skippedSteps"], [])
        self.assertIsNone(out["earlyReport"])

    def test_report_retry_keeps_original_gap(self):
        s = self.begin(2)
        self.call("fail", self.run, "--attempt", s["attempt"], "--missing", "baseline")
        self.call("report", self.run, "--attempt", s["attempt"])
        report = self.begin(7)
        self.call("fail", self.run, "--attempt", report["attempt"], "--missing", "writeError")
        self.call("report", self.run, "--attempt", report["attempt"], error="暂停状态")
        retry = self.call("retry", self.run, "--attempt", report["attempt"])
        self.draft(retry, "缺少基线，未定位根因")
        final = self.done(retry)
        self.assertEqual(final["missingEvidence"], ["baseline"])
        self.assertEqual(final["skippedSteps"], [2, 3, 4, 5, 6])
        self.assertEqual(final["completedSteps"], [1, 7])
        self.assertEqual(final["earlyReport"]["reason"], "FAILED")

    def test_legacy_early_report_recovers_skipped_steps(self):
        self.finish(2)
        self.finish(3, "--reproduction", "NOT_REPRODUCED")
        state = self.module().parse_state_text(self.state_path.read_text(encoding="utf-8"))
        for key in ("diagnosisType", "diagnosisReason", "skippedSteps"):
            state.pop(key)
        self.state_path.unlink()
        (self.folder / "run.json").write_text(json.dumps(state), encoding="utf-8")
        restored = self.call("status", self.run)
        self.assertEqual(restored["skippedSteps"], [4, 5, 6])
        self.assertIsNone(restored["diagnosisType"])
        self.assertEqual(self.finish(7)["completedSteps"], [1, 2, 3, 7])

    def test_corrupt_state_is_not_overwritten(self):
        self.state_path.write_text("# 中断的状态文件", encoding="utf-8")
        original = self.state_path.read_bytes()
        self.assertEqual(self.call("list", "DEMO-001")[0]["status"], "INVALID")
        self.call("status", self.run, error="状态操作中止")
        self.assertEqual(self.state_path.read_bytes(), original)

    def test_unreproduced(self):
        self.finish(2)
        out = self.finish(3, "--reproduction", "NOT_REPRODUCED")
        self.assertEqual(out["currentStep"], 7)
        self.assertEqual(out["skippedSteps"], [4, 5, 6])
        self.assertEqual(out["missingEvidence"], ["reproduction"])
        self.assertEqual(out["earlyReport"]["reason"], "NOT_REPRODUCED")

    def test_invalid_diagnosis_does_not_advance(self):
        step = self.begin(2)
        self.draft(step)
        self.done(step, "--diagnosis", CODE, "--reason", "测试", error="第 3、4 步")
        self.done(step)
        s = self.begin(3)
        self.draft(s)
        self.done(s, "--reproduction", "PARTIAL", "--diagnosis", DATA, error="--reason")
        self.done(s, "--reproduction", "PARTIAL", "--diagnosis", DATA,
                  "--reason", "  ", error="--reason")
        self.assertEqual(self.call("status", self.run), s)

    def test_legacy_json_upgrade_and_old_commands(self):
        module = self.module()
        state = module.parse_state_text(self.state_path.read_text(encoding="utf-8"))
        for key in ("diagnosisType", "diagnosisReason", "skippedSteps"):
            state.pop(key, None)
        self.state_path.unlink()
        legacy = self.folder / "run.json"
        legacy.write_text(json.dumps(state), encoding="utf-8-sig")
        self.assertEqual(len(self.call("list", "DEMO-001")), 1)
        recovered = self.call("status", self.run)
        self.assertEqual(recovered["runId"], state["runId"])
        self.assertTrue(self.state_path.exists())
        self.assertFalse(legacy.exists())
        self.finish(2)
        self.assertEqual(self.finish(3, "--reproduction", "PARTIAL")["currentStep"], 4)
        self.assertEqual(self.finish(4)["currentStep"], 5)

    def test_lock_excludes_second_process(self):
        module = self.module()
        before = self.state_path.read_bytes()
        with module.lock(self.folder):
            self.call("begin", self.run, "--step", 2, error="状态操作中止")
        self.assertEqual(self.state_path.read_bytes(), before)
        self.assertEqual(self.begin(2)["status"], "RUNNING")

    def test_atomic_replace_failure(self):
        module = self.module()
        original = self.state_path.read_bytes()
        with mock.patch.object(module.os, "replace", side_effect=OSError("模拟替换失败")):
            with self.assertRaises(OSError):
                module.save(self.folder, {"status": "FAILED"})
        self.assertEqual(original, self.state_path.read_bytes())
        self.assertEqual(list(self.folder.glob(".state-*.tmp")), [])
        self.assertEqual(self.call("status", self.run), self.initial)


if __name__ == "__main__":
    unittest.main()

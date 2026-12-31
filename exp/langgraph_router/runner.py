"""对照实验入口：一组共用输入、三个执行入口、同样的行为断言。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import executor
from contract import TOOLS
from fixtures import CASES
from graphs import build_agent_graph, build_auto_graph, build_workflow_graph, initial_state
from model import OnlineModel, ReplayModel

MODES = ("workflow", "agent", "auto")
BUILDERS = {
    "workflow": lambda: build_workflow_graph(),
    "agent": build_agent_graph,
    "auto": build_auto_graph,
}


def run_case(case, mode, model=None, online=False, budget=12):
    executor.set_model(OnlineModel() if online else (model or ReplayModel(case)))
    graph = BUILDERS[mode]()
    return graph.invoke(initial_state(case, mode, budget=budget),
                        config={"recursion_limit": 60})


def check_case(result, case_id):
    """B2 要求的「同样的行为断言」，三个入口共用。"""
    expected = CASES[case_id]["expected"]
    problems = []

    def ck(condition, message):
        if not condition:
            problems.append(message)

    # 只要产生业务进度或完成态，就必须能追溯到主线状态机的转换记录
    if result.get("status") == "COMPLETED" or result.get("skippedSteps"):
        ck(bool(result.get("authorityTransitions")), "完成/跳步绕过了主线状态机")
    for item in result.get("authorityTransitions", []):
        ck("from" in item and "to" in item, "权威转换记录不完整")
    ck(result.get("status") == "COMPLETED" or bool(result.get("stopReason")),
       "未收敛到终态")
    ck(len(result.get("trace", [])) >= 2, "轨迹不足以定位节点")
    for call in result.get("toolCalls", []):
        if call.get("status") == "ok":
            ck(call["name"] in TOOLS, "执行了白名单外的工具")
    for item in result.get("observations", []):
        ck(item["callId"] in {c.get("callId") for c in result.get("toolCalls", [])},
           "观察未绑定到工具调用")
    if "diagnosisType" in expected:
        ck(result.get("diagnosisType") == expected["diagnosisType"], "分流类型不符")
    if "skippedContains" in expected:
        skipped = set(result.get("skippedSteps", []))
        ck(all(n in skipped for n in expected["skippedContains"]), "跳过的步骤不符")
    if "status" in expected:
        ck(result.get("status") == expected["status"], "终态状态不符")
    if "minReplans" in expected:
        ck(result.get("replans", 0) >= expected["minReplans"], "未发生失败重规划")
    if expected.get("noCodeRootCause"):
        ck(result.get("diagnosisType") != "CODE_SUSPECTED", "证据不足却编造了代码根因")
    if expected.get("paused"):
        ck(bool(result.get("stopReason")) or result.get("status") == "BLOCKED",
           "证据不足未暂停")
    if "rejectionsContain" in expected:
        codes = {r["code"] for r in result.get("rejections", [])}
        ck(expected["rejectionsContain"] in codes, "未拒绝非法动作")
    if "maxCaptureCalls" in expected:
        count = sum(1 for c in result.get("toolCalls", [])
                    if c["name"] == "capture_network" and c.get("status") == "ok")
        ck(count <= expected["maxCaptureCalls"], "重复触发被执行了多次")
    if "stopReason" in expected:
        ck(result.get("stopReason") == expected["stopReason"], "停止原因不符")
        ck(bool(result.get("failedNode")), "轨迹无法定位失败节点")
        ck(any("cost" in t for t in result.get("trace", [])), "轨迹没有成本记录")
    return problems


def summary(result):
    return {
        "case": result.get("case"), "mode": result.get("mode"),
        "status": result.get("status"), "stopReason": result.get("stopReason"),
        "diagnosisType": result.get("diagnosisType"),
        "skippedSteps": result.get("skippedSteps"),
        "tools": [c["name"] for c in result.get("toolCalls", []) if c.get("status") == "ok"],
        "rejections": [r["code"] for r in result.get("rejections", [])],
        "replans": result.get("replans"), "handoffs": result.get("handoffs"),
        "transitions": len(result.get("authorityTransitions", [])),
        "budgetLeft": result.get("budgetCalls"),
    }


def compare_all():
    failures = 0
    for case in CASES:
        for mode in MODES:
            result = run_case(case, mode)
            problems = check_case(result, case)
            failures += len(problems)
            print("[{0}] {1:<22} {2}".format(
                "PASS" if not problems else "FAIL", case + "/" + mode,
                json.dumps(summary(result), ensure_ascii=False)))
            for problem in problems:
                print("       - " + problem)
    print("\n{0} 组执行，{1} 条断言失败".format(len(CASES) * len(MODES), failures))
    return failures


def main():
    parser = argparse.ArgumentParser(description="LangGraph 分流对照实验")
    parser.add_argument("--case", choices=list(CASES))
    parser.add_argument("--mode", choices=MODES, default="workflow")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--trace", action="store_true", help="输出完整轨迹 JSON")
    parser.add_argument("--online", action="store_true", help="使用在线模型占位（未配置则报错）")
    args = parser.parse_args()
    if args.all or not args.case:
        return 1 if compare_all() else 0
    result = run_case(args.case, args.mode, online=args.online)
    if args.trace:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        print(json.dumps(summary(result), ensure_ascii=False, indent=2))
    return 1 if check_case(result, args.case) else 0


if __name__ == "__main__":
    raise SystemExit(main())

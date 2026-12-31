"""四组共用的行为断言与摘要。"""
from core.contract import TOOLS
from core.fixtures import CASES


def check_case(result, case_id):
    """B2 要求的「同样的行为断言」，四组共用。"""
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
    if "stopReason" in expected:
        ck(result.get("stopReason") == expected["stopReason"], "停止原因不符")
    if expected.get("stopReason") == "MODEL_TIMEOUT":
        ck(bool(result.get("failedNode")), "轨迹无法定位失败节点")
        ck(any(t["event"] == "model_timeout" and t.get("recovery") and t.get("cost") == 1
               for t in result["trace"]), "超时缺少恢复依据或预算记录")
        ck(result["failedNode"] == ("decide" if result["requestedMode"] == "agent" else "triage"),
           "超时节点与执行路径不符")
    if case_id == "code-suspect":
        ck([o["tool"] for o in result["observations"] if o["status"] == "ok"]
           == ["capture_network", "find_trace", "read_version", "locate_code"],
           "请求、日志、版本与代码的证据链不完整")
        ck(all(i in result["completedSteps"] for i in range(3, 8)), "未完成代码路径")
    if case_id == "evidence-insufficient":
        ck(any(o["tool"] == "find_trace" and o["status"] == "empty"
               for o in result["observations"]), "未实际观察到日志缺口")
    captures = [o for o in result["observations"] if o["tool"] == "capture_network"]
    ck(len(captures) == 1, "采集应且仅应成功一次")
    ck(result["handoffs"] == int(result["requestedMode"] == "auto"
                               and case_id in ("evidence-insufficient", "stale-attempt", "duplicate-trigger")),
       "移交次数不符合预期")
    refs = {ref for obs in result["observations"] for ref in obs["evidence"]}
    for decision in result["decisions"]:
        ck(bool(decision["evidenceIds"]) and set(decision["evidenceIds"]) <= refs,
           "判断没有可核对的工具证据")
    return problems


def summary(result):
    return {
        "case": result["case"], "engine": result["engine"],
        "requestedMode": result["requestedMode"], "mode": result["mode"],
        "modelTurns": sum(e["event"] == "model_action" for e in result["trace"]),
        "failedNode": result.get("failedNode"),
        "status": result.get("status"), "stopReason": result.get("stopReason"),
        "diagnosisType": result.get("diagnosisType"),
        "skippedSteps": result.get("skippedSteps"),
        "tools": [c["name"] for c in result.get("toolCalls", []) if c.get("status") == "ok"],
        "rejections": [r["code"] for r in result.get("rejections", [])],
        "replans": result.get("replans"), "handoffs": result.get("handoffs"),
        "transitions": len(result.get("authorityTransitions", [])),
        "budgetLeft": result.get("budgetCalls"),
    }

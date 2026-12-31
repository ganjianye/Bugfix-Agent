"""工具契约：框架只暴露工具白名单，模型只能在允许集合里选动作。

业务校验复用主线 tools/run_state.py 的 require / DIAGNOSES / diagnosis_fields，
保证「框架重试仍经过同一业务校验」，不另造一套规则。
"""
from __future__ import annotations

import argparse
from tools import run_state as rs

DIAGNOSES = rs.DIAGNOSES
DECISION_ACTIONS = (
    "READ_CONTRACT", "READ_LOGS", "READ_VERSION", "LOCATE_CODE",
    "REPORT", "ASK_HUMAN", "REPLAN",
)
REPRODUCTIONS = ("REPRODUCED", "PARTIAL", "NOT_REPRODUCED")

TOOLS = {
    "read_ticket": {
        "desc": "读取当前运行的脱敏工单摘要",
        "params": {"runId": "str"},
    },
    "capture_network": {
        "desc": "按对照组采集复现请求与页面证据",
        "params": {"runId": "str", "group": "str"},
    },
    "find_trace": {
        "desc": "按已登记证据编号取回脱敏日志片段",
        "params": {"evidenceId": "str"},
    },
    "read_logs": {
        "desc": "读取已登记证据编号对应的日志摘要",
        "params": {"evidenceId": "str"},
    },
    "read_contract": {
        "desc": "读取某接口的契约约定",
        "params": {"routeId": "str"},
    },
    "read_version": {
        "desc": "读取部署版本与 Git SHA",
        "params": {"runId": "str"},
    },
    "locate_code": {
        "desc": "在已复核版本上定位文件与方法",
        "params": {"routeId": "str", "sha": "str"},
    },
}

STEP_TOOLS = {
    1: ("read_ticket",),
    2: ("read_ticket",),
    3: ("capture_network",),
    4: ("find_trace", "read_logs"),
    5: ("read_version",),
    6: ("locate_code", "read_contract"),
    7: (),
}
ALL_TOOLS = tuple(TOOLS)


class Rejected(Exception):
    """动作被契约拒绝，携带可写入轨迹的拒绝码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def allowed_tools(state):
    """workflow 模式按步骤收窄可用工具；agent 模式不收窄，只给整套白名单。"""
    if state.get("mode") in ("workflow", "auto"):
        return STEP_TOOLS.get(state.get("currentStep", 1), ())
    return ALL_TOOLS


def validate_call(state, action, allowed=None):
    """校验模型发起的工具请求，返回规范化参数。不通过则抛 Rejected。"""
    rs.require(action.get("type") == "tool", "动作类型必须是 tool")
    name = action.get("name")
    rs.require(isinstance(name, str), "工具名缺失")
    allowed = allowed if allowed is not None else allowed_tools(state)
    if name not in TOOLS:
        raise Rejected("UNKNOWN_TOOL", "工具不在白名单：" + name)
    args = action.get("args")
    rs.require(isinstance(args, dict), "参数必须是对象")
    expect = TOOLS[name]["params"]
    if set(args) != set(expect):
        raise Rejected("BAD_PARAMS", "工具 {0} 参数字段不匹配".format(name))
    for key, kind in expect.items():
        if kind == "str":
            rs.require(isinstance(args[key], str) and 0 < len(args[key]) <= 96,
                       "参数 {0} 必须是非空短字符串".format(key))
    if "runId" in args and args["runId"] != state.get("runId"):
        raise Rejected("WRONG_RUN", "运行编号与当前运行不一致")
    if "attempt" in action and action["attempt"] != state.get("attempt"):
        raise Rejected("STALE_ATTEMPT", "尝试编号已失效，结果不能提交")
    for key in ("evidenceId", "routeId", "sha"):
        if key in args and args[key] not in state.get("evidenceIds", []):
            raise Rejected("BAD_EVIDENCE", "引用了本次运行未登记的对象：" + key)
    if name == "locate_code":
        versions = [o for o in state["observations"] if o["tool"] == "read_version"
                    and o["status"] == "ok"]
        if not versions or args["sha"] not in versions[-1]["evidence"]:
            raise Rejected("UNVERIFIED_VERSION", "代码定位需要已核对的版本")
    signature = name + "|" + repr(sorted(args.items()))
    for call in state.get("toolCalls", []):
        if call.get("signature") == signature and call.get("status") == "ok":
            raise Rejected("DUPLICATE_CALL", "相同参数已返回相同观察，停止重复调用")
    if name not in allowed:
        raise Rejected("OUT_OF_SCOPE", "当前步骤/模式不允许该工具：" + name)
    if state.get("budgetCalls", 0) <= 0:
        raise Rejected("BUDGET_EXHAUSTED", "工具调用预算耗尽")
    return args, signature


def validate_decision(state, payload):
    """校验模型提交的结构化判断，禁止直接写 run.md。"""
    rs.require(isinstance(payload, dict), "判断必须是对象")
    for key in ("diagnosisType", "reason", "reproduction", "nextAction",
                "evidenceIds", "requiresHuman"):
        rs.require(key in payload, "判断缺少字段：" + key)
    rs.require(payload["diagnosisType"] in DIAGNOSES, "分流类型非法")
    rs.require(payload["reproduction"] in REPRODUCTIONS, "复现结论非法")
    rs.require(payload["nextAction"] in DECISION_ACTIONS, "下一步动作非法")
    rs.require(isinstance(payload["requiresHuman"], bool), "requiresHuman 必须是布尔值")
    rs.require(isinstance(payload["evidenceIds"], list), "evidenceIds 必须是列表")
    if not payload["evidenceIds"]:
        raise Rejected("BAD_EVIDENCE", "结论必须引用已采集的证据")
    for ref in payload["evidenceIds"]:
        if ref not in state.get("evidenceIds", []):
            raise Rejected("BAD_EVIDENCE", "判断引用了未登记证据：" + str(ref))
    rs.require(not payload.get("confirmedByHuman", False),
               "模型无权把报告标记为人工已确认")
    # 与主线 CLI 使用同一个分流校验函数。agent 模式没有步骤号，
    # 以「第 3 步分流登记」为等价复核点，避免为主线添加第二套校验规则。
    probe = dict(state)
    if probe.get("currentStep") not in (3, 4):
        probe["currentStep"] = 3
    args = argparse.Namespace(
        diagnosis=payload["diagnosisType"],
        reason=payload["reason"],
        reproduction=payload["reproduction"],
    )
    rs.diagnosis_fields(probe, args)
    return payload

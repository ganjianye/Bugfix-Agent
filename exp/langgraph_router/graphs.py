"""三种执行入口，共用同一套工具契约与权威状态机。

workflow : 固定 1→7，分流由 add_conditional_edges 表达，步骤只收窄允许的工具集合
agent    : 没有步骤节点，只暴露工具白名单，模型自主选工具 / 提交判断 / 失败重规划
auto     : 固定图起步，在分流点与失败点自主选择「继续固定路径」或「转 agent 自主路由」
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

import authority
import executor

MAX_REPLANS = 2
LIST_KEYS = (
    "trace", "toolCalls", "observations", "decisions", "rejections",
    "authorityTransitions", "evidenceIds", "completedSteps", "skippedSteps",
    "missingEvidence",
)


class RouterState(TypedDict, total=False):
    """图状态 = 执行上下文；业务进度只由 tools/run_state.py 的 complete_step 决定。"""
    case: str
    mode: str
    runId: str
    attempt: str
    currentStep: int
    status: str
    completedSteps: list
    skippedSteps: list
    diagnosisType: object
    diagnosisReason: object
    earlyReport: object
    missingEvidence: list
    reproduction: str
    observations: list
    toolCalls: list
    decisions: list
    rejections: list
    authorityTransitions: list
    trace: list
    budgetCalls: int
    failedNode: object
    replans: int
    replanReason: object
    pendingDecision: object
    lastDecision: object
    lastActionStatus: str
    lastOkCall: object
    evidenceIds: list
    stopReason: object
    handoffs: int


def copy_state(state):
    s = dict(state)
    for key in LIST_KEYS:
        s[key] = list(state.get(key, []))
    return s


def initial_state(case, mode, run_id="RUN-EXP-001", budget=12):
    """两个入口共用的初始输入。"""
    return {
        "case": case, "mode": mode, "runId": run_id,
        "attempt": "att-000", "currentStep": 1, "status": "READY",
        "completedSteps": [], "skippedSteps": [], "diagnosisType": None,
        "diagnosisReason": None, "earlyReport": None, "missingEvidence": [],
        "reproduction": "PARTIAL", "observations": [], "toolCalls": [],
        "decisions": [], "rejections": [], "authorityTransitions": [], "trace": [],
        "budgetCalls": budget, "failedNode": None, "replans": 0,
        "replanReason": None, "pendingDecision": None, "lastDecision": None,
        "lastActionStatus": "", "lastOkCall": None, "evidenceIds": [],
        "stopReason": None, "handoffs": 0,
    }


def _identity_map(*names):
    mapping = {name: name for name in names}
    mapping["__end__"] = END
    return mapping


# ---------- 共享节点 ----------

def report_node(state):
    s = copy_state(state)
    if s.get("status") == "COMPLETED":
        return s
    s["currentStep"] = 7
    authority.new_attempt(s)
    authority.advance(s)
    authority.trace(s, "report", "delivered")
    return s


def pause_node(state):
    s = copy_state(state)
    decision = s.get("lastDecision") or s.get("pendingDecision") or {}
    reason = s.get("stopReason") or (
        "NEEDS_HUMAN" if decision.get("requiresHuman") else "PAUSED")
    authority.pause(s, reason)
    return s


def replan_node(state):
    """失败重规划：换一次尝试编号让旧结果失效，仍受预算与次数约束。"""
    s = copy_state(state)
    s["replans"] = s.get("replans", 0) + 1
    if (s.get("stopReason") or s["replans"] > MAX_REPLANS
            or s.get("budgetCalls", 0) <= 0):
        authority.pause(s, s.get("stopReason") or "REPLAN_BUDGET_EXHAUSTED")
        return s
    authority.new_attempt(s)
    s["replanReason"] = None
    authority.trace(s, "replan", "replanned", attempt=s["attempt"],
                    basis=s.get("failedNode"))
    return s


# ---------- workflow 入口 ----------

def step_node(state, step):
    s = copy_state(state)
    s["currentStep"] = step
    authority.new_attempt(s)
    node = "s{0}".format(step)
    action = executor.ask_model(s, phase="tool", node=node)
    outcome = executor.execute_action(s, action, node)
    if outcome in ("rejected", "empty", "timeout"):
        s["failedNode"] = node
        s["replanReason"] = outcome
        return s
    if step not in s["completedSteps"]:
        s["completedSteps"].append(step)
    if step in (3, 4):
        decision_action = executor.ask_model(s, phase="triage", node="triage")
        outcome = executor.execute_action(s, decision_action, "triage")
        if outcome == "decision":
            decision = dict(s["pendingDecision"])
            s["lastDecision"] = decision
            authority.transition(s, decision)
            s["pendingDecision"] = None
            if decision.get("requiresHuman") or decision.get("nextAction") == "ASK_HUMAN":
                s["stopReason"] = "NEEDS_HUMAN"
        else:
            s["failedNode"] = "s3" if step == 3 else "s4"
            s["replanReason"] = outcome
    else:
        authority.advance(s)
    return s


def route_from_step(state, auto=False):
    if state.get("stopReason"):
        return "pause"
    if state.get("replanReason"):
        if auto and state.get("handoffs", 0) == 0:
            return "autonomous"
        return "replan"
    step = state.get("currentStep")
    if auto and state.get("diagnosisType") == "UNCLEAR" and step == 4 \
            and state.get("handoffs", 0) == 0:
        return "autonomous"
    if step == 7:
        return "report"
    if 2 <= step <= 6:
        return "s{0}".format(step)
    return "s2"


def route_after_replan(state, auto=False, agent_mode=False):
    if state.get("stopReason"):
        return "pause"
    if auto and not agent_mode and state.get("handoffs", 0) == 0:
        return "autonomous"
    node = state.get("failedNode") or "decide"
    if agent_mode:
        return "decide"
    return node if node.startswith("s") and node[1:].isdigit() else "s3"


def build_workflow_graph(agent_graph=None):
    auto = agent_graph is not None
    builder = StateGraph(RouterState)
    for step in range(1, 7):
        builder.add_node("s{0}".format(step),
                         lambda s, n=step: step_node(s, n))
    for name, fn in (("report", report_node), ("pause", pause_node),
                     ("replan", replan_node)):
        builder.add_node(name, fn)
    nodes = ["s1", "s2", "s3", "s4", "s5", "s6", "report", "pause", "replan"]
    if auto:
        def handoff_node(state):
            s = copy_state(state)
            s["handoffs"] = s.get("handoffs", 0) + 1
            s["mode"] = "agent"
            s["stopReason"] = None
            s["replanReason"] = None
            s["failedNode"] = None
            authority.trace(s, "handoff", "mode_switch",
                            fromMode="workflow", toMode="agent")
            return dict(agent_graph.invoke(s, config={"recursion_limit": 60}))

        builder.add_node("autonomous", handoff_node)
        nodes.append("autonomous")
        builder.add_conditional_edges("autonomous", after_autonomous,
                                      {"__end__": END, "report": "report",
                                       "pause": "pause"})
    mapping = _identity_map(*nodes)
    builder.add_edge(START, "s1")
    for step in range(1, 7):
        builder.add_conditional_edges("s{0}".format(step),
                                      lambda s, a=auto: route_from_step(s, a), mapping)
    builder.add_conditional_edges("replan", lambda s: route_after_replan(s, auto),
                                  mapping)
    builder.add_edge("report", END)
    builder.add_edge("pause", END)
    return builder.compile()


def after_autonomous(state):
    if state.get("status") == "COMPLETED" or state.get("stopReason"):
        return "__end__"
    if state.get("currentStep") == 7:
        return "report"
    return "pause"


# ---------- agent 入口 ----------

def decide_node(state):
    s = copy_state(state)
    # 没有步骤号：以「第 3 步分流登记」为等价复核点，避免另造校验规则。
    # 权威状态机给出的第 4 步（重新分流）必须保留，否则会原地循环。
    if s.get("currentStep") not in (3, 4, 7):
        s["currentStep"] = 3
    authority.new_attempt(s)
    action = executor.ask_model(s, phase=None, node="decide")
    outcome = executor.execute_action(s, action, "decide")
    s["lastActionStatus"] = outcome
    if outcome in ("rejected", "empty"):
        s["failedNode"] = "decide"
        s["replanReason"] = outcome
    return s


def submit_node(state):
    s = copy_state(state)
    decision = s.get("pendingDecision")
    if not decision:
        authority.pause(s, "NO_DECISION")
        return s
    s["lastDecision"] = dict(decision)
    authority.transition(s, decision)
    s["pendingDecision"] = None
    if decision.get("requiresHuman") or decision.get("nextAction") == "ASK_HUMAN":
        authority.pause(s, "NEEDS_HUMAN")
    return s


def route_decide(state):
    if state.get("stopReason"):
        return "pause"
    if state.get("replanReason"):
        return "replan"
    outcome = state.get("lastActionStatus")
    if outcome == "decision":
        return "submit"
    if outcome == "no_tool":
        return "submit"
    return "decide"


def route_submit(state):
    if state.get("stopReason"):
        return "pause"
    if state.get("status") == "COMPLETED":
        return "__end__"
    if state.get("currentStep") == 7:
        return "report"
    return "decide"


def build_agent_graph():
    builder = StateGraph(RouterState)
    for name, fn in (("decide", decide_node), ("submit", submit_node),
                     ("replan", replan_node), ("report", report_node),
                     ("pause", pause_node)):
        builder.add_node(name, fn)
    mapping = _identity_map("decide", "submit", "replan", "report", "pause")
    builder.add_edge(START, "decide")
    builder.add_conditional_edges("decide", route_decide, mapping)
    builder.add_conditional_edges("submit", route_submit, mapping)
    builder.add_conditional_edges("replan", lambda s: route_after_replan(s, agent_mode=True),
                                  mapping)
    builder.add_edge("report", END)
    builder.add_edge("pause", END)
    return builder.compile()


def build_auto_graph():
    return build_workflow_graph(agent_graph=build_agent_graph())

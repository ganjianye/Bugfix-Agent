"""两套编排器共享的节点操作。这里不依赖 LangGraph，不决定节点的调度顺序。"""
from __future__ import annotations

from typing import TypedDict

from . import authority, executor

MAX_REPLANS = 2
LIST_KEYS = (
    "trace", "toolCalls", "observations", "decisions", "rejections",
    "authorityTransitions", "evidenceIds", "completedSteps", "skippedSteps",
    "missingEvidence",
)


class RouterState(TypedDict, total=False):
    """图状态 = 执行上下文。业务进度只由 tools/run_state.py 的 complete_step 决定。"""
    case: str
    mode: str
    runId: str
    supplemental: bool
    plan: list
    draft: object
    attemptIndex: int
    attempt: object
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
    """四组共用的初始输入。"""
    return {
        "case": case, "mode": mode, "runId": run_id,
        "draft": None, "attemptIndex": 0, "attempt": "att-000", "currentStep": 1, "status": "READY",
        "completedSteps": [], "skippedSteps": [], "diagnosisType": None,
        "diagnosisReason": None, "earlyReport": None, "missingEvidence": [],
        "reproduction": "PARTIAL", "observations": [], "toolCalls": [],
        "decisions": [], "rejections": [], "authorityTransitions": [], "trace": [],
        "budgetCalls": budget, "failedNode": None, "replans": 0,
        "replanReason": None, "pendingDecision": None, "lastDecision": None,
        "lastActionStatus": "", "lastOkCall": None, "evidenceIds": [],
        "stopReason": None, "handoffs": 0,
    }


def report_node(state):
    s = copy_state(state)
    if s.get("status") == "COMPLETED":
        return s
    if s.get("diagnosisType") == "CODE_SUSPECTED":
        locations = [o for o in s["observations"] if o["tool"] == "locate_code" and o.get("finding")]
        if locations:
            s["diagnosisReason"] = locations[-1]["finding"]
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

def step_node(state, step, model):
    s = copy_state(state)
    s["currentStep"] = step
    authority.new_attempt(s)
    node = "s{0}".format(step)
    action = executor.ask_model(s, model, phase="tool", node=node)
    outcome = executor.execute_action(s, action, node)
    if outcome in ("rejected", "empty", "timeout"):
        s["failedNode"] = node
        s["replanReason"] = outcome
        return s
    if step in (3, 4):
        decision_action = executor.ask_model(s, model, phase="triage", node="triage")
        outcome = executor.execute_action(s, decision_action, "triage")
        if outcome == "decision":
            decision = dict(s["pendingDecision"])
            s["lastDecision"] = decision
            authority.transition(s, decision)
            s["pendingDecision"] = None
            if decision.get("requiresHuman") or decision.get("nextAction") == "ASK_HUMAN":
                s["stopReason"] = "NEEDS_HUMAN"
        else:
            s["failedNode"] = "triage" if outcome == "timeout" else node
            s["replanReason"] = outcome
    else:
        authority.advance(s)
    return s

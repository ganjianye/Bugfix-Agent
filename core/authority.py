"""桥接业务状态机。离线调度使用内存状态，推进和跳步调用主线 complete_step。"""
from __future__ import annotations

from .contract import rs


def new_attempt(state):
    """开启一次新尝试，旧尝试编号随即失效。"""
    rs.require(state.get("status") != "COMPLETED", "已结束，不能重复执行")
    state["attemptIndex"] += 1
    state["attempt"] = "att-{0:03d}".format(state["attemptIndex"])
    state["status"] = "RUNNING"
    return state["attempt"]


def trace(state, node, event, **extra):
    """写入可读轨迹，用于定位失败节点、成本与恢复依据，不记录模型隐藏推理。"""
    item = {
        "seq": len(state.get("trace", [])) + 1,
        "node": node,
        "event": event,
        "step": state.get("currentStep"),
        "attempt": state.get("attempt"),
        "budgetCalls": state.get("budgetCalls"),
    }
    item.update(extra)
    state.setdefault("trace", []).append(dict(item))
    return item


def advance(state):
    """固定步骤的推进：同样只调用主线的 complete_step，不另写进度。"""
    rs.require(state.get("status") == "RUNNING", "只有运行中的尝试可以推进")
    step = state["currentStep"]
    if step not in state["completedSteps"]:
        state["completedSteps"].append(step)
    before = (step, state["status"])
    rs.complete_step(state)
    state.setdefault("authorityTransitions", []).append({
        "from": list(before), "to": [state["currentStep"], state["status"]],
        "diagnosisType": state.get("diagnosisType"),
        "skippedSteps": list(state.get("skippedSteps", [])),
    })
    trace(state, "authority", "complete_step",
          toStep=state["currentStep"], toStatus=state["status"])
    return state


def pause(state, reason):
    """执行上下文的终止标记，不写 currentStep / skippedSteps。"""
    state["stopReason"] = reason
    if state.get("status") != "COMPLETED":
        state["status"] = "BLOCKED"
    trace(state, "pause", "paused", reason=reason)
    return state


def transition(state, decision):
    """把校验过的判断交给主线状态机；条件边只读取它的输出。"""
    rs.require(state.get("status") == "RUNNING", "只有运行中的尝试可以提交判断")
    state["reproduction"] = decision["reproduction"]
    state["diagnosisType"] = decision["diagnosisType"]
    state["diagnosisReason"] = decision["reason"]
    return advance(state)

"""执行器：模型发起动作，程序校验、执行只读工具、回传观察、登记轨迹。

节点限定每步允许的工具，模型决定动作，执行器只返回合成观察。
"""
from __future__ import annotations

from . import contract
from .authority import trace
from .fixtures import observation, registered_evidence


def model_context(state, phase=None):
    ok = [c for c in state.get("toolCalls", []) if c.get("status") == "ok"]
    return {
        "runId": state.get("runId"),
        "evidenceIds": list(state.get("evidenceIds", [])),
        "allowed": list(contract.allowed_tools(state)),
        "okCalls": len(ok),
        "usedOkTools": [c["name"] for c in ok],
        "lastOkCall": ok[-1] if ok else None,
        "phase": phase,
        "step": state["currentStep"],
        "observations": [dict(o, evidence=list(o["evidence"])) for o in state["observations"]],
        "supplemental": state.get("supplemental", False),
        "remaining": state["budgetCalls"],
        "plan": list(state.get("plan", [])),
        "replans": state.get("replans", 0),
    }


def ask_model(state, model, phase=None, node="decide"):
    action = model.decide(model_context(state, phase))
    trace(state, node, "model_action", actionType=action.get("type"),
          tool=action.get("name"))
    return action


def _register_evidence(state, refs):
    allowed = registered_evidence(state["case"])
    added = [ref for ref in refs if ref in allowed and ref not in state.get("evidenceIds", [])]
    state.setdefault("evidenceIds", []).extend(added)
    return added


def execute_action(state, action, node):
    """返回 ok / empty / rejected / decision / timeout / no_tool。"""
    kind = action.get("type")
    if kind == "timeout":
        state["failedNode"] = node
        state["stopReason"] = "MODEL_TIMEOUT"
        state["budgetCalls"] = max(0, state.get("budgetCalls", 0) - 1)
        trace(state, node, "model_timeout", cost=1, recovery="保留已有证据并转待复核")
        return "timeout"
    if kind == "no_tool":
        trace(state, node, "no_tool")
        return "no_tool"
    if kind == "decision":
        return submit_decision(state, action.get("payload"), node)
    if kind != "tool":
        contract.rs.require(False, "未知动作类型：" + str(kind))

    try:
        args, signature = contract.validate_call(state, action)
    except contract.Rejected as exc:
        state.setdefault("rejections", []).append(
            {"code": exc.code, "message": exc.message, "node": node})
        state.setdefault("toolCalls", []).append({
            "name": action.get("name"), "args": action.get("args"),
            "status": "rejected", "code": exc.code})
        trace(state, node, "rejected", code=exc.code)
        return "rejected"

    obs = observation(state["case"], action["name"])
    call_id = "TC-{0:03d}".format(len(state.get("toolCalls", [])) + 1)
    state.setdefault("toolCalls", []).append({
        "callId": call_id, "name": action["name"], "args": args,
        "status": "ok", "signature": signature})
    added = _register_evidence(state, obs.get("evidence", []))
    state.setdefault("observations", []).append({
        "callId": call_id, "tool": action["name"], "status": obs["status"],
        "summary": obs["summary"], "evidence": added})
    if "source" in obs:
        state["observations"][-1]["source"] = obs["source"]
        state["observations"][-1]["finding"] = obs.get("finding")
    state["budgetCalls"] = max(0, state.get("budgetCalls", 0) - 1)
    state["lastOkCall"] = {"name": action["name"], "args": args}
    trace(state, node, "tool", tool=action["name"], callId=call_id, cost=1)
    return "ok" if obs["status"] == "ok" else "empty"


def submit_decision(state, payload, node):
    """结构化判断只作为一致性校验输入，进度仍由权威状态机决定。"""
    try:
        contract.validate_decision(state, payload)
    except (contract.Rejected, ValueError) as exc:
        code = getattr(exc, "code", "BAD_DECISION")
        state.setdefault("rejections", []).append(
            {"code": code, "message": str(exc), "node": node})
        trace(state, node, "decision_rejected", code=code)
        return "rejected"
    state.setdefault("decisions", []).append(dict(payload))
    state["pendingDecision"] = dict(payload)
    return "decision"

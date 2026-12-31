"""模型适配层：离线固定回包（默认）与在线接口占位。

离线回包是「策略模型」：只根据当前允许的工具集合和证据集合选动作，
不读取隐藏推理，不写业务状态。四组共用同一个策略，保证对照公平。
"""
from __future__ import annotations

from .contract import TOOLS
from .fixtures import CASES


def args_for(name, context):
    params = TOOLS[name]["params"]
    evidence = context.get("evidenceIds", [])
    first = evidence[0] if evidence else "E01"
    values = {
        "runId": context.get("runId", ""),
        "group": "ALL",
        "evidenceId": first,
        "routeId": first,
        "sha": "demo-sha",
    }
    return {key: values[key] for key in params}


class ReplayModel:
    """离线可复放模型：相同上下文给出相同动作，不需要密钥。"""

    def __init__(self, case_id):
        self.case_id = case_id
        self.case = CASES[case_id]
        self.fired = set()
        self.turns = 0

    def _perturbation(self, context):
        ok_calls = context.get("okCalls", 0)
        for index, item in enumerate(self.case["perturbations"]):
            if index in self.fired or ok_calls < item["after"]:
                continue
            kind = item["type"]
            # 四组均对首个采集请求注入旧编号，避免固定流误测 read_ticket。
            if kind == "stale" and "capture_network" not in context["allowed"]:
                continue
            self.fired.add(index)
            if kind == "stale":
                allowed = context.get("allowed", ())
                name = next((p for p in self.case["preferred"] if p in allowed),
                            allowed[0] if allowed else self.case["preferred"][0])
                return {"type": "tool", "name": name,
                        "args": args_for(name, context), "attempt": "att-000"}
            if kind == "duplicate":
                last = context.get("lastOkCall")
                if last:
                    return {"type": "tool", "name": last["name"],
                            "args": dict(last["args"])}
            if kind == "timeout":
                return {"type": "timeout"}
        return None

    def decide(self, context):
        self.turns += 1
        injected = self._perturbation(context)
        if injected is not None:
            return injected
        if context["supplemental"]:
            if "read_logs" not in context["usedOkTools"]:
                return {"type": "tool", "name": "read_logs", "args": args_for("read_logs", context)}
            return self._conclusion(context, "补采日志指向测试数据缺少产品分类，建议修正数据后复测",
                                    "DATA_SUSPECTED", "REPORT")
        if self.case_id == "code-suspect" and not context["phase"]:
            # 工具选取依赖已成功的观察。由状态机决定当前可提交的业务判断。
            observed = {o["tool"] for o in context["observations"] if o["status"] == "ok"}
            tool = {3: "capture_network", 4: "find_trace", 5: "read_version",
                    6: "locate_code"}[context["step"]]
            if tool not in observed:
                return {"type": "tool", "name": tool, "args": args_for(tool, context)}
            if context["step"] == 4:
                return self._conclusion(context, "请求已关联到空指针异常，需核对部署版本",
                                        "CODE_SUSPECTED", "READ_VERSION")
            return self._decision_action(context)
        if context.get("phase") == "triage":
            return self._decision_action(context)
        allowed = context.get("allowed", ())
        used = set(context.get("usedOkTools", []))
        for name in self.case["preferred"]:
            if name in allowed and name not in used:
                return {"type": "tool", "name": name, "args": args_for(name, context)}
        if context.get("phase") == "tool":
            return {"type": "no_tool"}
        return self._decision_action(context)

    def _conclusion(self, context, reason, diagnosis, action):
        payload = dict(self.case["decision"], diagnosisType=diagnosis, reason=reason,
                       nextAction=action, evidenceIds=list(context["evidenceIds"]))
        return {"type": "decision", "payload": payload}

    def _decision_action(self, context):
        template = (self.case.get("decision_after_replan")
                    if context.get("replans", 0) > 0 else None)
        payload = dict(template or self.case["decision"])
        refs = [e for e in payload["evidenceIds"] if e in context.get("evidenceIds", [])]
        payload["evidenceIds"] = refs or context.get("evidenceIds", [])[:1]
        return {"type": "decision", "payload": payload}


class OnlineModel:
    """在线模型占位：本实验默认不接外部服务，明确区分回放与在线调用。"""

    def __init__(self, endpoint=None):
        self.endpoint = endpoint

    def decide(self, context):
        raise RuntimeError(
            "未配置在线模型。离线实验默认使用 ReplayModel 回放。"
            "接入真实模型前须先定义结构化输出契约、超时与用量记录。"
        )

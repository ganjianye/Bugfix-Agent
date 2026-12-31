"""原生 Python 调度器。步骤动作由 core 提供，循环、重试和终止由本模块控制。"""
from core.nodes import pause_node, replan_node, report_node, step_node


def run(state, model):
    if state["mode"] != "workflow":
        raise ValueError("原生执行器仅支持 workflow")
    for _ in range(60):
        if state["stopReason"]:
            return pause_node(state)
        if state["replanReason"]:
            state = replan_node(state)
            continue
        step = state["currentStep"]
        if step == 7:
            return report_node(state)
        if not 1 <= step <= 6:
            raise ValueError(f"无效步骤 {step}")
        state = step_node(state, step, model)
    raise RuntimeError("原生工作流超过 60 次调度限制")

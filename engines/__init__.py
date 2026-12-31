"""统一执行入口。原生组只使用 Python 标准库。"""
from core.fixtures import CASES
from core.model import OnlineModel, ReplayModel
from core.nodes import initial_state

GROUPS = {
    "A": ("native", "workflow"),
    "B": ("langgraph", "workflow"),
    "C": ("langgraph", "agent"),
    "D": ("langgraph", "auto"),
}


def run_case(case, mode="workflow", model=None, online=False, budget=12, *, engine="langgraph", run_id="RUN-EXP-001"):
    if (engine, mode) not in GROUPS.values():
        raise ValueError(f"不支持的执行组合 {engine}/{mode}")
    if case not in CASES or budget < 0:
        raise ValueError("未知案例或预算为负数")
    if engine == "native":
        from .native import run
    else:
        from .langgraph_router import run
    if online:
        model = OnlineModel()
    elif model is None:
        model = ReplayModel(case)
    state = initial_state(case, mode, run_id=run_id, budget=budget)
    result = run(state, model)
    return dict(result, engine=engine, requestedMode=mode)

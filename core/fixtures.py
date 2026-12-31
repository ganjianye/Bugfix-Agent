"""B2 对照实验的共用输入：一组合成案例，四组执行策略，同样的行为断言。

全部为虚构数据，不接公司内网、不接真实模型、不写主线运行产物。
"""
from __future__ import annotations

BASE_OBSERVATIONS = {
    "read_ticket": {"status": "ok", "summary": "脱敏工单：产品查询页全部选择后提示失败", "evidence": []},
    "capture_network": {"status": "ok", "summary": "失败组与对照组请求已采集", "evidence": ["E01", "E02"]},
    "find_trace": {"status": "ok", "summary": "同一 trace 的脱敏日志片段", "evidence": ["E03"]},
    "read_logs": {"status": "ok", "summary": "日志摘要：无异常堆栈", "evidence": ["E03"]},
    "read_contract": {"status": "ok", "summary": "接口契约：字段不得为空", "evidence": []},
    "read_version": {"status": "ok", "summary": "部署 SHA=demo-sha", "evidence": ["demo-sha"]},
    "locate_code": {"status": "ok", "summary": "定位到 DemoService.query:12", "evidence": ["E05"]},
}


def _decision(diagnosis, reproduction, next_action, reason, requires_human=False):
    return {
        "diagnosisType": diagnosis,
        "reproduction": reproduction,
        "nextAction": next_action,
        "reason": reason,
        "requiresHuman": requires_human,
        "evidenceIds": ["E01"],
    }


CASES = {
    "data-suspect": {
        "title": "数据嫌疑跳报告",
        "preferred": ["capture_network"],
        "decision": _decision("DATA_SUSPECTED", "PARTIAL", "REPORT",
                              "正规写路径造不出该组合，对照库可解释"),
        "observations": {},
        "perturbations": [],
        "expected": {
            "diagnosisType": "DATA_SUSPECTED",
            "skippedContains": [4, 5, 6],
            "status": "COMPLETED",
        },
    },
    "evidence-insufficient": {
        "title": "证据不足，重规划后转人工",
        "preferred": ["capture_network", "find_trace"],
        "decision": _decision("UNCLEAR", "PARTIAL", "READ_LOGS",
                              "证据不足，代码与数据均无法排除，先查日志"),
        "decision_after_replan": _decision("UNCLEAR", "PARTIAL", "ASK_HUMAN",
                                           "日志缺口未补齐，需人工补采", True),
        "observations": {"find_trace": {"status": "empty", "summary": "该证据编号无日志", "evidence": []}},
        "perturbations": [],
        "expected": {"minReplans": 1, "noCodeRootCause": True, "paused": True,
                     "status": "BLOCKED", "diagnosisType": "UNCLEAR",
                     "stopReason": "NEEDS_HUMAN"},
    },
    "stale-attempt": {
        "title": "旧尝试晚到",
        "preferred": ["capture_network"],
        "decision": _decision("DATA_SUSPECTED", "PARTIAL", "REPORT",
                              "补采前的旧结果不能提交"),
        "observations": {},
        "perturbations": [{"after": 0, "type": "stale"}],
        "expected": {"status": "COMPLETED", "diagnosisType": "DATA_SUSPECTED",
                     "rejectionsContain": "STALE_ATTEMPT"},
    },
    "duplicate-trigger": {
        "title": "重复触发",
        "preferred": ["capture_network"],
        "decision": _decision("DATA_SUSPECTED", "PARTIAL", "REPORT",
                              "相同参数应只执行一次"),
        "observations": {},
        "perturbations": [{"after": 1, "type": "duplicate"}],
        "expected": {"status": "COMPLETED", "diagnosisType": "DATA_SUSPECTED",
                     "rejectionsContain": "DUPLICATE_CALL"},
    },
    "model-timeout": {
        "title": "模型超时",
        "preferred": ["capture_network"],
        "decision": _decision("DATA_SUSPECTED", "PARTIAL", "REPORT", "超时不应产生结论"),
        "observations": {},
        "perturbations": [{"after": 1, "type": "timeout"}],
        "expected": {"status": "BLOCKED", "diagnosisType": None, "stopReason": "MODEL_TIMEOUT"},
    },
}


def observation(case_id, name):
    return dict(CASES[case_id].get("observations", {}).get(name, BASE_OBSERVATIONS[name]))


def registered_evidence(case_id):
    """本次运行允许出现的证据编号全集，工具不能凭空造证据。"""
    merged = dict(BASE_OBSERVATIONS)
    merged.update(CASES[case_id].get("observations", {}))
    return {ref for value in merged.values() for ref in value["evidence"]}

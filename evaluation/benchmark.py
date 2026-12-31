"""执行 A/B/C/D 四组离线对照。结果含每次计时、首轮轨迹和可复核的结果摘要。"""
import argparse
import json
import math
import platform
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from core.fixtures import CASES
from engines import GROUPS, run_case
from evaluation.checks import check_case, summary


def source_id():
    root = Path(__file__).resolve().parents[1]
    files = [root / "tools/run_state.py", root / "main.py"]
    for folder in ("core", "engines", "evaluation"):
        files.extend((root / folder).glob("*.py"))
    digest = sha256()
    for file in sorted(files, key=lambda p: p.as_posix()):
        digest.update(file.relative_to(root).as_posix().encode() + b"\0")
        digest.update(file.read_text(encoding="utf-8").encode() + b"\0")
    return digest.hexdigest()


def mismatches(left, right):
    return sorted(key for key in (left.keys() | right.keys()) - {"engine"}
                  if key not in left or key not in right or left[key] != right[key])


def compare(repeat):
    if repeat < 1:
        raise ValueError("至少执行一轮")
    meta = dict(utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                system=platform.system(), python=platform.python_version(),
                langgraph=version("langgraph"), sourceSha256=source_id(),
                repeats=repeat, budget=12, model="ReplayModel")
    rows = {(group, case): dict(group=group, case=case, elapsedMs=[], problems=[])
            for case in CASES for group in GROUPS}
    groups = list(GROUPS)
    # 预热每种模式，排除首次导入和解释器启动，正式执行仍包含每次建图。
    for engine, mode in GROUPS.values():
        run_case("data-suspect", mode, engine=engine)
    for turn in range(repeat):
        for index, case in enumerate(CASES):
            shift = (index + turn) % len(groups)
            current = {}
            for group in groups[shift:] + groups[:shift]:
                engine, mode = GROUPS[group]
                row = rows[group, case]
                start = perf_counter_ns()
                state = run_case(case, mode, engine=engine, budget=meta["budget"])
                row["elapsedMs"].append((perf_counter_ns() - start) / 1e6)
                current[group] = state
                if turn == 0:
                    row["state"] = state
                    row["summary"] = summary(state)
                errors = check_case(state, case)
                if row["state"] != state:
                    errors.append("同组合重放结果发生变化")
                row["problems"].extend(f"第 {turn + 1} 轮 {msg}" for msg in errors)
            diff = mismatches(current["A"], current["B"])
            if diff:
                for group in ("A", "B"):
                    rows[group, case]["problems"].append(
                        f"第 {turn + 1} 轮 A/B 输出不一致 {diff}")
    return dict(meta=meta, rows=list(rows.values()))


def aggregate(data):
    for group, (engine, mode) in GROUPS.items():
        rows = [r for r in data["rows"] if r["group"] == group]
        briefs = [r["summary"] for r in rows]
        times = sorted(t for r in rows for t in r["elapsedMs"])
        yield dict(group=group, engine=engine, mode=mode,
                   passed=sum(not r["problems"] for r in rows), total=len(rows),
                   completed=sum(s["status"] == "COMPLETED" for s in briefs),
                   blocked=sum(s["status"] == "BLOCKED" for s in briefs),
                   tools=sum(len(s["tools"]) for s in briefs),
                   rejected=sum(len(s["rejections"]) for s in briefs),
                   turns=sum(s["modelTurns"] for s in briefs),
                   replans=sum(s["replans"] for s in briefs),
                   handoffs=sum(s["handoffs"] for s in briefs),
                   mean=mean(times), p50=median(times), p95=times[math.ceil(.95*len(times))-1])


def render(data):
    meta = data["meta"]
    lines = [
        "# 四组离线实验结果", "",
        f"运行时间 {meta['utc']} · {meta['system']} · Python {meta['python']} · "
        f"LangGraph {meta['langgraph']} · {meta['model']}", "",
        f"每组 {len(CASES)} 个合成场景，每个重复 {meta['repeats']} 次，"
        f"共 {len(data['rows']) * meta['repeats']} 次正式执行。"
        "每组预热一次，每次使用全新的回放模型和状态。", "",
        "## 行为统计", "",
        "按每个案例的首轮计数。通过要求所有轮次断言成立、结果稳定，且 A/B 除引擎名外逐字段一致。"
        "符合预期地暂停也算通过。工具执行包含返回空观察的请求，拒绝单列。", "",
        "| 组 | 引擎 / 模式 | 通过 | 完成 | 阻塞 | 回放决策 | 工具执行 | 拒绝 | 重规划 | 移交 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    totals = list(aggregate(data))
    for row in totals:
        lines.append("| {group} | {engine} / {mode} | {passed}/{total} | {completed} | "
                     "{blocked} | {turns} | {tools} | {rejected} | {replans} | {handoffs} |".format(**row))
    lines.extend(["", "## 本机单次耗时（毫秒）", "",
                  "统计所有正式轮次，计时含状态初始化、图构建与执行，不含断言和写文件。"
                  "P50 取中位数，P95 取升序第 ⌈0.95 × 样本数⌉ 项。", "",
                  "| 组 | 平均 | P50 | P95 |", "|---|---:|---:|---:|"])
    for row in totals:
        lines.append("| {group} | {mean:.3f} | {p50:.3f} | {p95:.3f} |".format(**row))
    lines.extend(["", "## 逐案核对", "",
                  "| 案例 | 组 | 入口 → 结束 | 业务终态 | 停止原因或分流 | 拒绝码 | 重规划 / 移交 | 验收 |",
                  "|---|---|---|---|---|---|---|---|"])
    for row in data["rows"]:
        s = row["summary"]
        outcome = s["stopReason"] or s["diagnosisType"] or "—"
        rejects = ", ".join(s["rejections"]) or "—"
        verdict = "FAIL" if row["problems"] else "PASS"
        lines.append(f"| {row['case']} | {row['group']} | {s['requestedMode']} → {s['mode']} | "
                     f"{s['status']} | {outcome} | {rejects} | {s['replans']} / {s['handoffs']} | {verdict} |")
    lines.extend(["", "## 复核依据", "",
                  "[原始结果与轨迹](results.json) 保留每格首轮状态、全部耗时和所有失败原因。"
                  "未测真实模型准确率、Token、API 费用、网络耗时或跨进程恢复。", "",
                  f"实验源文件摘要 SHA-256 `{meta['sourceSha256']}`", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", required=True, help="执行四组全部案例")
    parser.add_argument("--repeat", type=int, default=10)
    parser.add_argument("--output", type=Path, help="可选，写入 report.md 和 results.json")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("repeat 必须大于 0")
    data = compare(args.repeat)
    report = render(data)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "results.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (args.output / "report.md").write_text(report, encoding="utf-8")
    print(report)
    return int(any(r["problems"] for r in data["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())

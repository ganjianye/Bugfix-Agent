"""运行单组离线案例，可选输出完整轨迹。"""
import argparse
import json

from core.fixtures import CASES
from engines import GROUPS, run_case
from evaluation.checks import check_case, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("native", "langgraph"), default="native")
    parser.add_argument("--mode", choices=("workflow", "agent", "auto"), default="workflow")
    parser.add_argument("--case", choices=CASES, help="默认执行该组全部案例")
    parser.add_argument("--trace", action="store_true", help="输出含节点和观察的完整 JSON")
    args = parser.parse_args()
    if (args.engine, args.mode) not in GROUPS.values():
        parser.error("native 只支持 workflow，agent 和 auto 请使用 langgraph")
    results = []
    for case in [args.case] if args.case else CASES:
        result = run_case(case, args.mode, engine=args.engine)
        row = result if args.trace else summary(result)
        results.append(dict(row, problems=check_case(result, case)))
    print(json.dumps(results[0] if args.case else results, ensure_ascii=False, indent=2))
    return int(any(row["problems"] for row in results))


if __name__ == "__main__":
    raise SystemExit(main())

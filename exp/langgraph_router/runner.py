"""对照实验入口：一组共用输入、三个执行入口、同样的行为断言。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.fixtures import CASES
from engines import run_case
from evaluation.checks import check_case, summary

MODES = ("workflow", "agent", "auto")


def compare_all():
    failures = 0
    for case in CASES:
        for mode in MODES:
            result = run_case(case, mode)
            problems = check_case(result, case)
            failures += len(problems)
            print("[{0}] {1:<22} {2}".format(
                "PASS" if not problems else "FAIL", case + "/" + mode,
                json.dumps(summary(result), ensure_ascii=False)))
            for problem in problems:
                print("       - " + problem)
    print("\n{0} 组执行，{1} 条断言失败".format(len(CASES) * len(MODES), failures))
    return failures


def main():
    parser = argparse.ArgumentParser(description="LangGraph 分流对照实验")
    parser.add_argument("--case", choices=list(CASES))
    parser.add_argument("--mode", choices=MODES, default="workflow")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--trace", action="store_true", help="输出完整轨迹 JSON")
    parser.add_argument("--online", action="store_true", help="使用在线模型占位（未配置则报错）")
    args = parser.parse_args()
    if args.online:
        parser.error("仅支持离线回放，未配置在线模型")
    if args.all or not args.case:
        return 1 if compare_all() else 0
    result = run_case(args.case, args.mode, online=args.online)
    if args.trace:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        print(json.dumps(summary(result), ensure_ascii=False, indent=2))
    return 1 if check_case(result, args.case) else 0


if __name__ == "__main__":
    raise SystemExit(main())

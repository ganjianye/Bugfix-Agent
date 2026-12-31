"""BugFix Agent task state. Local ticket/state/artifacts only. Python 3.9+."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "输入" / "tickets"
RUNS = ROOT / "运行产物"
RUN_FILE = "run.md"
LEGACY_RUN_FILE = "run.json"
STATE_FENCE = "json:bugfix-state"
STATE_BLOCK = re.compile(
    rf"```{re.escape(STATE_FENCE)}\n(.*?)\n```",
    re.DOTALL,
)
FILES = {
    2: "02-上下文.md",
    3: "03-复现路径与Network.md",
    4: "04-查日志-结果.md",
    5: "05-部署版本-结果.md",
    6: "06-代码定位-结果.md",
    7: "07-定位报告.md",
}
PAUSED = {"BLOCKED", "NEEDS_RECAPTURE", "FAILED"}
DATE_DIR = re.compile(r"\d{4}-\d{2}-\d{2}")
DIAGNOSES = ("CODE_SUSPECTED", "DATA_SUSPECTED", "UNCLEAR")
HINT = {
    "READY": "读取当前步骤说明，再用 begin --step 开始",
    "RUNNING": "继续本次尝试。确已中断且无执行者时才可 retry",
    "BLOCKED": "补齐缺项后 retry，或用 report 提前出报告",
    "NEEDS_RECAPTURE": "补采前用 retry 开始第 3 步的新尝试，或用 report",
    "FAILED": "排除失败原因后 retry，或用 report",
    "COMPLETED": "流程已结束，待开发核对。不要再次执行",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identifier(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[\w-]{1,96}", value)
        and not re.fullmatch(r"(?i:con|prn|aux|nul|com\d|lpt\d)", value),
        "工单编号或运行编号非法，仅接受字母、数字、下划线和短横线",
    )
    return value


def inside(base, path):
    resolved = path.resolve()
    require(base.resolve() in resolved.parents, "路径超出约定目录")
    return resolved


def load_ticket(path):
    path = inside(INPUT, path)
    require(
        path.parent == INPUT.resolve() and path.suffix == ".json",
        "只接受 输入/tickets/ 下的 JSON 文件",
    )
    data = path.read_bytes()
    obj = json.loads(data.decode("utf-8-sig"))
    require(isinstance(obj, dict), "工单必须是 JSON 对象")
    missing = [key for key in ("env", "actual", "expected") if not present(obj.get(key))]
    if not (present(obj.get("account")) or present(obj.get("accountRef"))):
        missing.append("account/accountRef")
    if not (present(obj.get("path")) or present(obj.get("steps"))):
        missing.append("path/steps")
    require(not missing, "工单缺少 " + ", ".join(missing))
    ticket = identifier(obj.get("ticket") or path.stem)
    require(path.stem == ticket, "工单编号必须与文件名一致")
    return ticket, sha(data)


def present(value):
    return bool(value.strip()) if isinstance(value, str) else bool(value)


def record(state, action):
    state["updatedAt"] = now()
    state["nextAction"] = HINT[state["status"]]
    if state["currentStep"] == 7 and state["status"] in PAUSED:
        state["nextAction"] = "解决报告生成问题后 retry，仍须登记第 7 步报告"
    state["history"].append(
        {
            "at": state["updatedAt"],
            "action": action,
            "status": state["status"],
            "step": state["currentStep"],
            "attempt": state["attempt"],
            "missingEvidence": list(state["missingEvidence"]),
        }
    )


def render_markdown(state):
    arts = state.get("artifacts") or {}
    rows = []
    for step in sorted(arts, key=lambda x: int(x)):
        item = arts[step]
        rows.append(
            "| {0} | `{1}` | `{2}` |".format(
                step, item.get("attempt") or "", item.get("path") or ""
            )
        )
    art_table = "\n".join(rows) if rows else "| （无） |  |  |"
    hist = state.get("history") or []
    hist_lines = []
    for event in hist[-12:]:
        miss = ",".join(event.get("missingEvidence") or []) or "-"
        hist_lines.append(
            "| {at} | {action} | {status} | {step} | `{attempt}` | {miss} |".format(
                at=event.get("at", ""),
                action=event.get("action", ""),
                status=event.get("status", ""),
                step=event.get("step", ""),
                attempt=event.get("attempt") or "",
                miss=miss,
            )
        )
    hist_table = "\n".join(hist_lines) if hist_lines else "| （无） |  |  |  |  |  |"
    early = state.get("earlyReport")
    early_txt = json.dumps(early, ensure_ascii=False) if early else "无"
    miss = ", ".join(state.get("missingEvidence") or []) or "无"
    payload = json.dumps(state, ensure_ascii=False, indent=2)
    return (
        "# BugFix 运行状态\n"
        "\n"
        "| 项 | 值 |\n"
        "|----|-----|\n"
        "| ticket | `{ticket}` |\n"
        "| runId | `{runId}` |\n"
        "| status | **{status}** |\n"
        "| currentStep | {currentStep} |\n"
        "| completedSteps | {completedSteps} |\n"
        "| reproduction | {reproduction} |\n"
        "| diagnosisType | {diagnosis} |\n"
        "| diagnosisReason | {reason} |\n"
        "| skippedSteps | {skipped} |\n"
        "| attempt（进行中） | `{attempt}` |\n"
        "| draft | `{draft}` |\n"
        "| missingEvidence | {miss} |\n"
        "| nextAction | {nextAction} |\n"
        "| earlyReport | {early} |\n"
        "| updatedAt | {updatedAt} |\n"
        "\n"
        "## 有效产物（以本表为准；同一步多个 attempts 目录时认这里）\n"
        "\n"
        "| 步骤 | attempt | path |\n"
        "|------|---------|------|\n"
        "{art_table}\n"
        "\n"
        "## 最近历史\n"
        "\n"
        "| at | action | status | step | attempt | missing |\n"
        "|----|--------|--------|------|---------|---------|\n"
        "{hist_table}\n"
        "\n"
        "> 机器状态在下方代码块；请勿手改代码块，应通过 `tools/run_state.py` 更新。\n"
        "\n"
        "```" + STATE_FENCE + "\n"
        "{payload}\n"
        "```\n"
    ).format(
        ticket=state.get("ticket"),
        runId=state.get("runId"),
        status=state.get("status"),
        currentStep=state.get("currentStep"),
        completedSteps=state.get("completedSteps"),
        reproduction=state.get("reproduction"),
        diagnosis=state.get("diagnosisType") or "未登记",
        reason=(state.get("diagnosisReason") or "无").replace("|", "&#124;"),
        skipped=state.get("skippedSteps", []),
        attempt=state.get("attempt") or "无",
        draft=state.get("draft") or "无",
        miss=miss,
        nextAction=state.get("nextAction") or "",
        early=early_txt,
        updatedAt=state.get("updatedAt") or "",
        art_table=art_table,
        hist_table=hist_table,
        payload=payload,
    )


def parse_state_text(text):
    text = text.lstrip("\ufeff")
    match = STATE_BLOCK.search(text)
    if match:
        return json.loads(match.group(1))
    return json.loads(text)


def has_run_file(folder):
    return (folder / RUN_FILE).is_file() or (folder / LEGACY_RUN_FILE).is_file()


def run_date(run):
    """目录日期取 runId 前缀的 UTC 日期（YYYY-MM-DD），保证目录与编号一致。"""
    match = re.match(r"^(\d{4})(\d{2})(\d{2})T\d{6}Z-", run)
    require(match is not None, "运行编号缺少日期前缀，无法定位日期目录")
    return "{0}-{1}-{2}".format(*match.groups())


def run_folders(ticket):
    """新布局 日期/工单/运行 与旧布局 工单/运行 下的运行目录。"""
    if not RUNS.is_dir():
        return []
    folders = []
    legacy = RUNS / ticket
    if legacy.is_dir():
        folders.extend(sorted(p for p in legacy.iterdir() if p.is_dir()))
    for day in sorted(RUNS.iterdir()):
        if day.is_dir() and DATE_DIR.fullmatch(day.name):
            tdir = day / ticket
            if tdir.is_dir():
                folders.extend(sorted(p for p in tdir.iterdir() if p.is_dir()))
    return folders


def locate(parts):
    require(
        len(parts) in (2, 3),
        "运行标识格式应为 日期/工单编号/运行编号，或 工单编号/运行编号",
    )
    if len(parts) == 3:
        day, ticket, run = parts
        ticket, run = identifier(ticket), identifier(run)
        require(
            bool(DATE_DIR.fullmatch(day)) and day == run_date(run),
            "日期目录应为 YYYY-MM-DD，且与运行编号前缀一致",
        )
        folder = inside(RUNS, RUNS / day / ticket / run)
    else:
        ticket, run = map(identifier, parts)
        try:
            folder = inside(RUNS, RUNS / run_date(run) / ticket / run)
        except ValueError:
            folder = None
        if not (folder and has_run_file(folder)):
            folder = inside(RUNS, RUNS / ticket / run)
    require(
        folder.parent.name == ticket and folder.name == run and has_run_file(folder),
        "找不到对应状态。旧目录不可按文件名推断进度",
    )
    return folder


def save(folder, state):
    payload = render_markdown(state)
    fd, name = tempfile.mkstemp(dir=folder, prefix=".state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            out.write(payload)
            if not payload.endswith("\n"):
                out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, folder / RUN_FILE)
        legacy = folder / LEGACY_RUN_FILE
        if legacy.is_file():
            legacy.unlink()
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def lock(folder):
    with (folder / ".state.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if os.fstat(handle.fileno()).st_size == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def init(path):
    ticket, digest = load_ticket(path)
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:12]
    folder = inside(RUNS, RUNS / run_date(run) / ticket / run)
    folder.mkdir(parents=True, exist_ok=False)
    state = {
        "schemaVersion": 1,
        "ticket": ticket,
        "runId": run,
        "inputSha256": digest,
        "createdAt": now(),
        "currentStep": 2,
        "completedSteps": [1],
        "status": "READY",
        "attempt": None,
        "attemptCount": {},
        "reproduction": "UNKNOWN",
        "diagnosisType": None,
        "diagnosisReason": None,
        "skippedSteps": [],
        "missingEvidence": [],
        "draft": None,
        "artifacts": {},
        "history": [],
        "earlyReport": None,
    }
    record(state, "validated_ticket")
    save(folder, state)
    return folder, state


def restore(folder):
    path = folder / RUN_FILE
    if not path.is_file():
        path = folder / LEGACY_RUN_FILE
    require(path.is_file(), "找不到 run.md / run.json")
    state = parse_state_text(inside(folder, path).read_text(encoding="utf-8-sig"))
    require(
        state["schemaVersion"] == 1
        and state["runId"] == folder.name
        and state["ticket"] == folder.parent.name,
        "状态版本、工单或 runId 不匹配",
    )
    ticket, digest = load_ticket(INPUT / (state["ticket"] + ".json"))
    # Earlier schema-1 runs lack routing metadata. Do not invent a diagnosis.
    state.setdefault("diagnosisType", None)
    state.setdefault("diagnosisReason", None)
    skipped = [n for n in range(2, state["currentStep"]) if n not in state["completedSteps"]]
    state.setdefault("skippedSteps", skipped)
    require(state["skippedSteps"] == skipped, "跳过步骤与已完成步骤不一致")
    require(
        ticket == state["ticket"] and digest == state["inputSha256"],
        "原始工单已变化，请新建运行，禁止复用旧证据",
    )
    for step in state["completedSteps"]:
        if step == 1:
            continue
        item = state["artifacts"][str(step)]
        file = inside(folder, folder / item["path"])
        require(
            file.is_file() and sha(file.read_bytes()) == item["sha256"],
            "步骤 {0} 的证据缺失或变化，请恢复原文件或新建运行".format(step),
        )
    return state


def start(folder, state):
    step = state["currentStep"]
    token = uuid.uuid4().hex[:16]
    draft = Path("attempts") / "{0:02d}-{1}".format(step, token) / FILES[step]
    inside(folder, folder / draft.parent).mkdir(parents=True, exist_ok=False)
    counts = state["attemptCount"]
    counts[str(step)] = counts.get(str(step), 0) + 1
    state.update(status="RUNNING", attempt=token, draft=draft.as_posix())


def route_report(state, reason, missing):
    """Keep completed artifacts and record only the steps we actually bypass."""
    step = state["currentStep"]
    state["earlyReport"] = {
        "fromStep": step, "reason": reason, "missingEvidence": list(missing)
    }
    state["skippedSteps"] = [n for n in range(2, 7) if n not in state["completedSteps"]]
    state.update(currentStep=7, status="READY", missingEvidence=list(missing),
                 attempt=None, draft=None)


def diagnosis_fields(state, args):
    step = state["currentStep"]
    if args.diagnosis is None:
        require(args.reason is None, "--reason 须配合 --diagnosis")
        require(step != 4 or state["diagnosisType"] != "UNCLEAR",
                "第 3 步未判定，查日志后须用 --diagnosis 和 --reason 重新分流")
        return {}  # Old clients supplied only --reproduction.
    require(step in (3, 4), "仅第 3、4 步可以登记分流")
    reason = (args.reason or "").strip()
    require(0 < len(reason) <= 200 and reason.isprintable() and "```" not in reason,
            "请用 --reason 填写 1～200 字的单行脱敏依据")
    require(not (args.reproduction == "NOT_REPRODUCED" and args.diagnosis == "CODE_SUSPECTED"),
            "未复现不能直接登记代码嫌疑，请核对分流")
    return {"diagnosisType": args.diagnosis, "diagnosisReason": reason}


def complete_step(state):
    step = state["currentStep"]
    state.update(attempt=None, draft=None)
    if step == 7:
        missing = (state["earlyReport"] or {}).get("missingEvidence", [])
        state.update(status="COMPLETED", missingEvidence=list(missing))
    elif step == 3 and state["reproduction"] == "NOT_REPRODUCED":
        route_report(state, "NOT_REPRODUCED", ["reproduction"])
    elif step in (3, 4) and state["diagnosisType"] == "DATA_SUSPECTED":
        route_report(state, "DATA_SUSPECTED", [])
    elif step == 4 and state["diagnosisType"] == "UNCLEAR":
        route_report(state, "UNCLEAR", ["diagnosis"])
    else:
        state.update(status="READY", currentStep=step + 1, missingEvidence=[])


def advance(folder, state, args):
    step, status, cmd = state["currentStep"], state["status"], args.command
    require(status != "COMPLETED", "已结束，不能重复执行")
    if cmd == "begin":
        require(status == "READY" and args.step == step, "步骤或状态不符，请先查看 status")
        start(folder, state)
        record(state, cmd)
        return
    require(
        state["attempt"] and args.attempt == state["attempt"],
        "尝试编号已失效，请重新查看 status",
    )
    if cmd == "retry":
        require(
            status in PAUSED or (status == "RUNNING" and args.interrupted),
            "仅暂停或失败可重试。中断恢复优先沿用现有 attempt",
        )
        start(folder, state)
    elif cmd == "report":
        require(status in PAUSED and step < 7, "仅允许从第 2 至 6 步的暂停状态转报告")
        route_report(state, status, state["missingEvidence"])
    else:
        require(status == "RUNNING", "请先开始步骤，已暂停时用 retry")
        if cmd in ("block", "fail"):
            require(
                all(
                    re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,39}", key)
                    for key in args.missing
                ),
                "缺项仅填写字段代号，例如 requestId，不要传入原始值",
            )
            state["missingEvidence"] = list(dict.fromkeys(args.missing))
            if cmd == "fail":
                state["status"] = "FAILED"
            elif args.recapture:
                require(step == 3, "只有步骤 3 可标记需补采")
                state.update(status="NEEDS_RECAPTURE", reproduction="PARTIAL")
            else:
                state["status"] = "BLOCKED"
        elif cmd == "done":
            require(
                (step == 3) == bool(args.reproduction),
                "仅第 3 步必须填写 --reproduction，其他步骤不要填写",
            )
            fields = diagnosis_fields(state, args)
            path = inside(folder, folder / state["draft"])
            require(path.is_file(), "请先将本次产物写入 draft 指定的新文件")
            data = path.read_bytes()
            require(data.decode("utf-8-sig").strip(), "产物不可为空")
            state["artifacts"][str(step)] = {
                "path": state["draft"],
                "sha256": sha(data),
                "attempt": state["attempt"],
                **fields,
            }
            state.update(fields)
            state["completedSteps"].append(step)
            if step == 3:
                state["reproduction"] = args.reproduction
            record(state, "accepted_artifact")
            complete_step(state)
    record(state, cmd)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("init").add_argument("file", type=Path)
    commands.add_parser("list").add_argument("ticket", type=identifier)
    for cmd in ("status", "begin", "done", "block", "fail", "retry", "report"):
        sub = commands.add_parser(cmd)
        sub.add_argument("run", help="日期/工单编号/运行编号，或 工单编号/运行编号")
        if cmd == "begin":
            sub.add_argument("--step", type=int, required=True)
        elif cmd != "status":
            sub.add_argument("--attempt", required=True)
        if cmd in ("block", "fail"):
            sub.add_argument("--missing", nargs="+", required=True)
        if cmd == "block":
            sub.add_argument("--recapture", action="store_true")
        if cmd == "retry":
            sub.add_argument("--interrupted", action="store_true")
        if cmd == "done":
            sub.add_argument("--diagnosis", choices=DIAGNOSES,
                             help="第 3 步分流，或在第 4 步根据日志重新分流")
            sub.add_argument("--reason", help="分流依据（脱敏，不含账号和原始日志）")
            sub.add_argument(
                "--reproduction",
                choices=["REPRODUCED", "PARTIAL", "NOT_REPRODUCED"],
            )
    return p


def main():
    args = parser().parse_args()
    if args.command == "list":
        items = []
        seen = set()
        for folder in run_folders(args.ticket):
            if not has_run_file(folder):
                continue
            key = folder.relative_to(RUNS).as_posix()
            if key in seen:
                continue
            seen.add(key)
            path = folder / RUN_FILE
            if not path.is_file():
                path = folder / LEGACY_RUN_FILE
            try:
                state = parse_state_text(
                    inside(folder, path).read_text(encoding="utf-8-sig")
                )
                require(
                    state["ticket"] == args.ticket
                    and state["runId"] == folder.name,
                    "编号不匹配",
                )
                items.append(
                    {
                        "run": key,
                        "status": state["status"],
                        "currentStep": state["currentStep"],
                        "updatedAt": state["updatedAt"],
                    }
                )
            except (OSError, ValueError, KeyError, TypeError):
                items.append({"run": key, "status": "INVALID"})
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return
    if args.command == "init":
        folder, state = init(args.file)
    else:
        parts = args.run.replace("\\", "/").split("/")
        folder = locate(parts)
        with lock(folder):
            state = restore(folder)
            if args.command != "status":
                advance(folder, state, args)
                save(folder, state)
            elif (folder / LEGACY_RUN_FILE).is_file() and not (folder / RUN_FILE).is_file():
                save(folder, state)
    info = {k: v for k, v in state.items() if k != "history"}
    info["run"] = folder.relative_to(RUNS).as_posix()
    info["date"] = run_date(state["runId"])
    info["directory"] = str(folder)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit("状态操作中止：{0}".format(exc))

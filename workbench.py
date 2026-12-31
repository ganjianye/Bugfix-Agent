"""Local, offline BugFix workbench. Run python workbench.py after building frontend."""
import argparse
from collections import OrderedDict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from threading import Lock
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from core.fixtures import CASES
from engines import GROUPS, run_case
from engines.langgraph_router import resume_with_logs

DIST = Path(__file__).resolve().parent / "frontend" / "dist"


class Workbench:
    def __init__(self):
        self.runs = OrderedDict()
        self.lock = Lock()

    def snapshot(self):
        with self.lock:
            return {"cases": [{"id": k, "title": v["title"]} for k, v in CASES.items()],
                    "groups": GROUPS, "history": list(reversed(self.runs.values()))}

    def execute(self, options):
        if set(options) != {"case", "budget", "group"}:
            raise ValueError("参数不完整或包含未知字段")
        case, budget, group = options["case"], options["budget"], options["group"]
        if not isinstance(case, str) or case not in CASES or not isinstance(group, str) or group not in GROUPS:
            raise ValueError("案例或模式无效")
        if type(budget) is not int or not 1 <= budget <= 24:
            raise ValueError("工具预算须为 1～24 的整数")
        engine, mode = GROUPS[group]
        run_id = "RUN-" + uuid4().hex[:10].upper()
        start = perf_counter()
        state = run_case(case, mode, budget=budget, engine=engine, run_id=run_id)
        entry = {"group": group, "budget": budget, "state": state,
                 "elapsedMs": round((perf_counter() - start) * 1000, 3),
                 "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        with self.lock:
            self.runs[run_id] = entry
            if len(self.runs) > 50:
                self.runs.popitem(last=False)
        return entry

    def resume(self, options):
        if set(options) != {"runId"} or not isinstance(options["runId"], str):
            raise ValueError("只接受运行编号")
        with self.lock:
            key = options["runId"]
            if key not in self.runs:
                raise ValueError("运行已过期，请重新诊断")
            prev = self.runs[key]
            start = perf_counter()
            updated = resume_with_logs(prev["state"])
            row = dict(prev, state=updated,
                       elapsedMs=round(prev["elapsedMs"] + (perf_counter() - start) * 1000, 3))
            self.runs[key] = row
            self.runs.move_to_end(key)
            return row


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        hosts = {f"{name}:{self.server.server_port}" for name in ("127.0.0.1", "localhost")}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in
                {"http://" + host for host in hosts | {"localhost:5173", "127.0.0.1:5173"}}):
            self.send_data(403, {"error": "仅限本地访问"})
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        path = urlsplit(self.path).path
        if path == "/api/workspace":
            return self.send_data(200, self.server.app.snapshot())
        if path == "/":
            path = "/index.html"
        file = (DIST / path.lstrip("/")).resolve()
        if ((path == "/index.html" or path.startswith("/assets/"))
                and DIST in file.parents and file.is_file()):
            mime = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file)[0]
            return self.send_data(200, file.read_bytes(), mime or "application/octet-stream")
        self.send_data(404, {"error": "页面不存在，请先构建 frontend"})

    def do_POST(self):
        if not self.local():
            return
        routes = {"/api/run": self.server.app.execute, "/api/resume": self.server.app.resume}
        if self.path not in routes:
            return self.send_data(404, {"error": "接口不存在"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 2048:
                raise ValueError("仅接受 2 KB 以内的 JSON")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("请传入 JSON 对象")
            result = routes[self.path](body)
        except (ValueError, RecursionError) as exc:
            return self.send_data(400, {"error": str(exc)})
        except Exception:
            self.log_error("Agent execution failed")
            return self.send_data(500, {"error": "诊断失败，请检查本地服务日志"})
        self.send_data(200, result)


def create_server(port=8765):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.app = Workbench()
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    with create_server(parser.parse_args().port) as server:
        print(f"BugFix Agent · http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()

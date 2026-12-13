"""Unit tests for `tools/serve_local_llm.py` supervisor, UI & Pause/Resume lifecycle."""
from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import serve_local_llm as sll


_MOCK_WORKER_SCRIPT = """
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

port = int(sys.argv[1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/v1/models":
            b = json.dumps({"object": "list", "data": [{"id": "mock-qwen36"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        _ = self.rfile.read(n)
        b = json.dumps({
            "choices": [{"message": {"content": "<think>ignored</think>{\\"ok\\": true}"}}],
            "usage": {"completion_tokens": 5},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

HTTPServer(("127.0.0.1", port), H).serve_forever()
"""


def _free_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _req(method: str, url: str, body: dict | None = None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data = json.dumps(body).encode("utf-8") if body is not None else (b"{}" if method == "POST" else None)
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with opener.open(req, timeout=10) as resp:
        return resp.status, resp.read().decode("utf-8")


def test_supervisor_ui_pause_resume_and_oneshot():
    ctrl_port = _free_port()
    work_port = _free_port()
    sup = sll.LocalLlmSupervisor(
        model_id="mlx-community/Qwen3.6-35B-A3B-4bit",
        model_path="/tmp/mock-model",
        host="127.0.0.1",
        port=ctrl_port,
        worker_port=work_port,
        worker_cmd_factory=lambda p: [sys.executable, "-c", _MOCK_WORKER_SCRIPT, str(p)],
    )
    srv = sll.make_control_server(sup)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{ctrl_port}"
    try:
        sup.start()
        assert sup.wait_until_ready(15.0)

        code, html_body = _req("GET", f"{base}/")
        assert code == 200 and "Local LLM Control Console" in html_body

        _, st_txt = _req("GET", f"{base}/api/state")
        st = json.loads(st_txt)
        assert st["state"] == "running" and st["worker_pid"] is not None

        code, models_txt = _req("GET", f"{base}/v1/models")
        assert code == 200 and "mock-qwen36" in models_txt

        code, ask_txt = _req("POST", f"{base}/api/ask", {"prompt": "ping", "json_mode": True})
        assert code == 200
        ask_obj = json.loads(ask_txt)
        assert ask_obj["parsed_json"] == {"ok": True}
        assert "<think>" not in ask_obj["content"]

        _, pause_txt = _req("POST", f"{base}/api/pause")
        paused = json.loads(pause_txt)
        assert paused["state"] == "paused" and paused["worker_pid"] is None

        try:
            _req("GET", f"{base}/v1/models")
            raise AssertionError("expected 503 when paused")
        except urllib.error.HTTPError as err:
            assert err.code == 503

        _, res_txt = _req("POST", f"{base}/api/resume")
        assert json.loads(res_txt)["state"] in ("starting", "running")
        assert sup.wait_until_ready(15.0)
        code, _ = _req("GET", f"{base}/v1/models")
        assert code == 200
    finally:
        sup.pause()
        srv.shutdown()
        srv.server_close()

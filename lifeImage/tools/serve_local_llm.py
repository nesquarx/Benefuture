"""Shared Apple Silicon MLX OpenAI-compatible server, RAM-freeing supervisor & web UI.

Runs a lightweight HTTP control plane & OpenAI reverse proxy on `http://127.0.0.1:8080`:
- `GET /`            -> Standalone Local LLM Control Console (`tools/local_llm_ui.html`)
- `GET /api/state`   -> Live status (`running` | `starting` | `paused`), worker PID, RSS GB
- `POST /api/pause`  -> Unloads worker `mlx_lm.server` immediately to free ~19 GB RAM
- `POST /api/resume` -> Reloads worker `mlx_lm.server` on internal port `--worker-port`
- `POST /api/ask`    -> One-shot prompt against `Qwen3.6-35B-A3B-4bit`
- `/v1/*`            -> OpenAI-compatible API proxied to the worker (`503` when paused)
"""
from __future__ import annotations

import argparse
import collections
import html
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import local_runner as lr

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8080
DEFAULT_WORKER_PORT = 8081
DEFAULT_PROMPT_CACHE_BYTES = 512 * 1024 ** 2  # 512 MiB cap avoids Metal OOM under long DRE prompts on 32 GB Macs
VENV_BIN = Path(sys.executable).parent
UI_PATH = ROOT / "tools" / "local_llm_ui.html"


def _opener_for(url: str) -> urllib.request.OpenerDirector:
    if url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def build_server_cmd(
    model_path: str | Path,
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    max_tokens: int = 2048,
    prompt_cache_size: int = 4,
    prompt_cache_bytes: int = DEFAULT_PROMPT_CACHE_BYTES,
    server_bin: Path | None = None,
) -> list[str]:
    """Build the `mlx_lm.server` command pointing directly to the offline snapshot directory."""
    exe = str(server_bin or (VENV_BIN / "mlx_lm.server"))
    return [
        exe,
        "--model",
        str(model_path),
        "--host",
        host,
        "--port",
        str(int(port)),
        "--max-tokens",
        str(int(max_tokens)),
        "--chat-template-args",
        '{"enable_thinking":false}',
        "--prompt-cache-size",
        str(int(prompt_cache_size)),
        "--prompt-cache-bytes",
        str(int(prompt_cache_bytes)),
    ]


def launchd_plist_xml(
    model_path: str | Path,
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    worker_port: int = DEFAULT_WORKER_PORT,
    log_dir: Path | None = None,
    server_bin: Path | None = None,
) -> str:
    """Return a ready-to-save macOS LaunchAgent XML plist starting the supervisor + UI."""
    del model_path, server_bin  # supervisor resolves cached snapshot at startup
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "serve",
        "--host",
        host,
        "--port",
        str(int(port)),
        "--worker-port",
        str(int(worker_port)),
    ]
    logs = Path(log_dir or (ROOT / "data/library/local_loop"))
    args_xml = "\n".join(f"      <string>{html.escape(arg)}</string>" for arg in cmd)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
  <dict>
    <key>Label</key>
    <string>com.benefuture.local-llm</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>EnvironmentVariables</key>
    <dict>
      <key>HF_HUB_OFFLINE</key>
      <string>1</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{html.escape(str(logs / 'local_llm_server.out.log'))}</string>
    <key>StandardErrorPath</key>
    <string>{html.escape(str(logs / 'local_llm_server.err.log'))}</string>
  </dict>
</plist>
"""


def _extract_prompt_preview(body: bytes | None, limit: int = 240) -> str:
    """Safely extract a compact prompt preview from an OpenAI JSON request body."""
    if not body:
        return ""
    try:
        obj = json.loads(body.decode("utf-8", "replace"))
    except Exception:
        return ""
    if not isinstance(obj, dict):
        return ""
    raw_text = ""
    msgs = obj.get("messages")
    if isinstance(msgs, list) and msgs:
        user_msgs = [m for m in msgs if isinstance(m, dict) and m.get("role") == "user"]
        picked = user_msgs[-1] if user_msgs else (msgs[-1] if isinstance(msgs[-1], dict) else {})
        content = picked.get("content")
        if isinstance(content, str):
            raw_text = content
    elif isinstance(obj.get("prompt"), str):
        raw_text = obj["prompt"]
    collapsed = " ".join(raw_text.split())
    if len(collapsed) > limit:
        return collapsed[: limit - 1] + "…"
    return collapsed


def _proc_rss_gb(pid: int | None) -> float:
    if not pid:
        return 0.0
    try:
        out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(int(pid))], text=True, stderr=subprocess.DEVNULL).strip()
        kb = int(out) if out.isdigit() else 0
        return round(kb / (1024 ** 2), 3)
    except Exception:
        return 0.0


class LocalLlmSupervisor:
    """Thread-safe lifecycle & reverse proxy controller for the local MLX worker."""

    def __init__(
        self,
        *,
        model_id: str = lr.DEFAULT_MODEL_ID,
        model_path: str | Path | None = None,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        worker_port: int = DEFAULT_WORKER_PORT,
        max_tokens: int = 2048,
        worker_cmd_factory: Callable[[int], list[str]] | None = None,
    ) -> None:
        self.model_id = model_id
        self.model_path = Path(model_path) if model_path is not None else lr.local_snapshot_path(model_id)
        self.host = host
        self.port = int(port)
        self.worker_port = int(worker_port)
        self.max_tokens = int(max_tokens)
        self._worker_cmd_factory = worker_cmd_factory

        self._lock = threading.RLock()
        self._proc: subprocess.Popen[bytes] | None = None
        self._state = "paused"
        self._started_at: float | None = None
        self._total_requests = 0
        self._total_prompt_tokens = 0
        self._total_completion_tokens = 0
        self._in_flight_requests = 0
        self._recent_tps: collections.deque[float] = collections.deque(maxlen=10)
        self._last_tok_per_s: float | None = None
        self._recent_outputs: collections.deque[dict[str, Any]] = collections.deque(maxlen=5)
        self._active_prompt_preview: str | None = None
        self._last_token_at_mono: float | None = None
        self._last_token_at_epoch: float | None = None
        self._last_error: str | None = None
        self._consecutive_worker_502 = 0
        self._gen = 0

    @property
    def worker_base(self) -> str:
        return f"http://127.0.0.1:{self.worker_port}"

    def _build_worker_cmd(self) -> list[str]:
        if self._worker_cmd_factory is not None:
            return self._worker_cmd_factory(self.worker_port)
        if self.model_path is None:
            raise FileNotFoundError(
                f"MLX model {self.model_id!r} is not cached locally. Run: hf download {self.model_id}"
            )
        return build_server_cmd(self.model_path, host="127.0.0.1", port=self.worker_port, max_tokens=self.max_tokens)

    def _poll_ready(self, gen: int, timeout_s: float = 90.0) -> None:
        deadline = time.monotonic() + timeout_s
        models_url = f"{self.worker_base}/v1/models"
        opener = _opener_for(models_url)
        while time.monotonic() < deadline:
            with self._lock:
                if self._gen != gen or self._state == "paused":
                    return
                proc = self._proc
                if proc is None or proc.poll() is not None:
                    rc = proc.returncode if proc else None
                    self._state = "error"
                    self._last_error = f"worker exited unexpectedly during startup (code {rc})"
                    self._proc = None
                    return
            try:
                with opener.open(models_url, timeout=2.0) as resp:
                    if 200 <= getattr(resp, "status", 200) < 300:
                        with self._lock:
                            if self._gen == gen and self._state == "starting":
                                self._state = "running"
                                self._last_error = None
                        return
            except Exception:
                pass
            time.sleep(0.35)
        with self._lock:
            if self._gen == gen and self._state == "starting":
                self._state = "error"
                self._last_error = "worker healthcheck timed out before becoming ready"

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                return self.state()
            cmd = self._build_worker_cmd()
            env = dict(os.environ, HF_HUB_OFFLINE="1")
            for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
                env.pop(k, None)
            self._gen += 1
            gen = self._gen
            self._last_error = None
            self._started_at = time.monotonic()
            self._state = "starting"
            self._proc = subprocess.Popen(cmd, env=env)
            threading.Thread(target=self._poll_ready, args=(gen,), daemon=True).start()
            return self.state()

    def resume(self) -> dict[str, Any]:
        return self.start()

    def pause(self) -> dict[str, Any]:
        with self._lock:
            self._gen += 1
            proc = self._proc
            self._proc = None
            self._state = "paused"
            self._started_at = None
            self._last_error = None
        if proc is not None and proc.poll() is None:
            try:
                proc.send_signal(signal.SIGTERM)
                proc.wait(timeout=8.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=4.0)
                except subprocess.TimeoutExpired:
                    pass
        return self.state()

    def state(self) -> dict[str, Any]:
        with self._lock:
            proc = self._proc
            if proc is not None and proc.poll() is not None and self._state in ("running", "starting"):
                self._last_error = f"worker exited unexpectedly (code {proc.returncode})"
                self._state = "error"
                self._proc = None
                proc = None
            pid = proc.pid if proc is not None else None
            uptime = round(time.monotonic() - self._started_at, 1) if (self._started_at and proc is not None) else None
            avg_tps = round(sum(self._recent_tps) / len(self._recent_tps), 2) if self._recent_tps else None
            last_token_age_s = (
                round(max(0.0, time.monotonic() - self._last_token_at_mono), 1)
                if self._last_token_at_mono is not None
                else None
            )
            last_token_at = (
                round(self._last_token_at_epoch, 3)
                if self._last_token_at_epoch is not None
                else None
            )
            return {
                "state": self._state,
                "model_id": self.model_id,
                "snapshot_path": str(self.model_path) if self.model_path else None,
                "host": self.host,
                "port": self.port,
                "worker_port": self.worker_port,
                "worker_pid": pid,
                "worker_rss_gb": _proc_rss_gb(pid),
                "uptime_s": uptime,
                "total_requests": self._total_requests,
                "total_prompt_tokens": self._total_prompt_tokens,
                "total_completion_tokens": self._total_completion_tokens,
                "total_tokens": self._total_prompt_tokens + self._total_completion_tokens,
                "avg_tok_per_s": avg_tps,
                "last_tok_per_s": self._last_tok_per_s,
                "last_token_at": last_token_at,
                "last_token_age_s": last_token_age_s,
                "in_flight_requests": self._in_flight_requests,
                "has_glimpse": bool(self._recent_outputs or self._active_prompt_preview),
                "last_error": self._last_error,
            }

    def glimpse(self) -> dict[str, Any]:
        with self._lock:
            recent = list(reversed(self._recent_outputs))
            avg_tps = round(sum(self._recent_tps) / len(self._recent_tps), 2) if self._recent_tps else None
            last_token_age_s = (
                round(max(0.0, time.monotonic() - self._last_token_at_mono), 1)
                if self._last_token_at_mono is not None
                else None
            )
            last_token_at = (
                round(self._last_token_at_epoch, 3)
                if self._last_token_at_epoch is not None
                else None
            )
            return {
                "latest": recent[0] if recent else None,
                "recent": recent,
                "in_flight_requests": self._in_flight_requests,
                "active_prompt_preview": self._active_prompt_preview,
                "total_prompt_tokens": self._total_prompt_tokens,
                "total_completion_tokens": self._total_completion_tokens,
                "avg_tok_per_s": avg_tps,
                "last_token_at": last_token_at,
                "last_token_age_s": last_token_age_s,
            }

    def wait_until_ready(self, timeout_s: float = 30.0) -> bool:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            st = self.state()["state"]
            if st == "running":
                return True
            if st in ("paused", "error"):
                return False
            time.sleep(0.2)
        return False

    def proxy_v1(self, method: str, path: str, body: bytes | None, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        st = self.state()["state"]
        if st == "paused":
            msg = {
                "error": {
                    "message": f"Local LLM is paused to free RAM. Resume at http://{self.host}:{self.port}",
                    "type": "server_paused",
                }
            }
            return 503, {"Content-Type": "application/json"}, json.dumps(msg).encode("utf-8")
        if st == "starting" and not self.wait_until_ready(30.0):
            return 503, {"Content-Type": "application/json"}, json.dumps({"error": {"message": "worker starting or unavailable"}}).encode("utf-8")
        if self.state()["state"] != "running":
            return 503, {"Content-Type": "application/json"}, json.dumps({"error": {"message": self._last_error or "worker unavailable"}}).encode("utf-8")

        url = f"{self.worker_base}{path}"
        req_path = path.split("?", 1)[0]
        is_gen = method.upper() == "POST" and req_path in ("/v1/chat/completions", "/v1/completions")
        req_preview = _extract_prompt_preview(body) if is_gen else ""
        t0 = time.monotonic()
        if is_gen:
            with self._lock:
                self._in_flight_requests += 1
                self._active_prompt_preview = req_preview or "(generating…)"
        fwd_headers = {
            k: v for k, v in headers.items()
            if k.lower() not in ("host", "content-length", "connection", "accept-encoding")
        }
        req = urllib.request.Request(url, data=body if method.upper() in ("POST", "PUT", "PATCH") else None, headers=fwd_headers, method=method.upper())
        opener = _opener_for(url)
        try:
            with opener.open(req, timeout=300) as resp:
                raw = resp.read()
                status_code = getattr(resp, "status", 200)
                ctype = resp.headers.get("Content-Type", "application/json")
                dt = max(1e-6, time.monotonic() - t0)
                with self._lock:
                    self._total_requests += 1
                    if 200 <= status_code < 300:
                        self._consecutive_worker_502 = 0
                if is_gen and 200 <= status_code < 300:
                    try:
                        data = json.loads(raw.decode("utf-8"))
                        usage = data.get("usage") or {}
                        choices = data.get("choices") or []
                        raw_text = ""
                        reasoning = ""
                        if choices and isinstance(choices[0], dict):
                            msg = choices[0].get("message")
                            if isinstance(msg, dict):
                                if isinstance(msg.get("content"), str):
                                    raw_text = msg["content"]
                                rc = msg.get("reasoning_content") or msg.get("reasoning")
                                if isinstance(rc, str) and rc.strip():
                                    reasoning = rc.strip()
                            elif isinstance(choices[0].get("text"), str):
                                raw_text = choices[0]["text"]
                        if reasoning and reasoning not in raw_text:
                            raw_glimpse = f"<think>\n{reasoning}\n</think>\n{raw_text}"
                        else:
                            raw_glimpse = raw_text
                        prompt_toks = int(usage.get("prompt_tokens") or 0)
                        comp_toks = int(usage.get("completion_tokens") or (len(raw_glimpse.split()) if raw_glimpse else 0))
                        tps = round(comp_toks / dt, 2) if comp_toks > 0 else None
                        with self._lock:
                            self._total_prompt_tokens += prompt_toks
                            self._total_completion_tokens += comp_toks
                            if comp_toks > 0 or prompt_toks > 0:
                                self._last_token_at_mono = time.monotonic()
                                self._last_token_at_epoch = time.time()
                            if tps is not None:
                                self._last_tok_per_s = tps
                                self._recent_tps.append(tps)
                            self._recent_outputs.append({
                                "timestamp": time.strftime("%H:%M:%S"),
                                "path": req_path,
                                "prompt_tokens": prompt_toks,
                                "completion_tokens": comp_toks,
                                "latency_s": round(dt, 2),
                                "tok_per_s": tps,
                                "prompt_preview": req_preview,
                                "output_preview": raw_glimpse[:1600],
                            })
                    except Exception:
                        pass
                return status_code, {"Content-Type": ctype}, raw
        except urllib.error.HTTPError as err:
            return err.code, {"Content-Type": err.headers.get("Content-Type", "application/json")}, err.read()
        except Exception as exc:
            should_recycle = False
            with self._lock:
                self._consecutive_worker_502 += 1
                if self._consecutive_worker_502 >= 2 and self._state == "running":
                    self._consecutive_worker_502 = 0
                    should_recycle = True
            if should_recycle:
                def _recycle_worker() -> None:
                    self.pause()
                    self.start()

                threading.Thread(target=_recycle_worker, daemon=True).start()
            return 502, {"Content-Type": "application/json"}, json.dumps({"error": {"message": str(exc)}}).encode("utf-8")
        finally:
            if is_gen:
                with self._lock:
                    self._in_flight_requests = max(0, self._in_flight_requests - 1)
                    if self._in_flight_requests == 0:
                        self._active_prompt_preview = None

    def ask(
        self,
        prompt: str,
        *,
        system: str = "You are a concise, accurate assistant.",
        temperature: float = 0.0,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> dict[str, Any]:
        st = self.state()["state"]
        if st == "paused":
            raise RuntimeError("Local LLM is paused to free RAM; click Resume first.")
        if st == "starting" and not self.wait_until_ready(30.0):
            raise RuntimeError("Local LLM worker did not become ready in time.")
        t0 = time.monotonic()
        payload = {
            "model": self.model_id,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
            "chat_template_kwargs": {"enable_thinking": False},
        }
        code, _, raw = self.proxy_v1(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload).encode("utf-8"),
            {"Content-Type": "application/json"},
        )
        dt = time.monotonic() - t0
        if code >= 400:
            raise RuntimeError(f"worker HTTP {code}: {raw.decode('utf-8', 'replace')[:300]}")
        data = json.loads(raw.decode("utf-8"))
        text = lr.strip_thinking(data["choices"][0]["message"]["content"])
        ntok = int((data.get("usage") or {}).get("completion_tokens") or max(1, len(text.split())))
        out: dict[str, Any] = {
            "content": text,
            "latency_s": round(dt, 3),
            "completion_tokens": ntok,
            "tokens_per_sec": round(ntok / dt, 2) if dt > 0 else None,
        }
        if json_mode:
            out["parsed_json"] = lr.extract_json_object(text)
        return out


class _ControlHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_control_server(supervisor: LocalLlmSupervisor, ui_path: Path = UI_PATH) -> _ControlHTTPServer:
    """Create the multi-threaded HTTP control plane + OpenAI `/v1/*` proxy."""
    ui_file = Path(ui_path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send(self, code: int, ctype: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj: Any) -> None:
            self._send(code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def _read_body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n > 0 else b""

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                body = ui_file.read_bytes() if ui_file.exists() else b"<h1>Local LLM UI missing</h1>"
                self._send(200, "text/html; charset=utf-8", body)
                return
            if path == "/api/state":
                self._send_json(200, supervisor.state())
                return
            if path == "/api/glimpse":
                self._send_json(200, supervisor.glimpse())
                return
            if path.startswith("/v1/"):
                code, hdrs, raw = supervisor.proxy_v1("GET", self.path, None, dict(self.headers))
                self._send(code, hdrs.get("Content-Type", "application/json"), raw)
                return
            self._send_json(404, {"error": f"unknown endpoint {path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            body = self._read_body()
            if path == "/api/pause":
                self._send_json(200, supervisor.pause())
                return
            if path == "/api/resume":
                self._send_json(200, supervisor.resume())
                return
            if path == "/api/ask":
                try:
                    req = json.loads(body.decode("utf-8") or "{}")
                    prompt = str(req.get("prompt") or "").strip()
                    if not prompt:
                        self._send_json(400, {"error": "prompt is required"})
                        return
                    res = supervisor.ask(
                        prompt,
                        system=str(req.get("system") or "You are a concise, accurate assistant."),
                        temperature=float(req.get("temperature") or 0.0),
                        max_tokens=int(req.get("max_tokens") or 512),
                        json_mode=bool(req.get("json_mode")),
                    )
                    self._send_json(200, res)
                except Exception as exc:
                    code = 503 if "paused" in str(exc).lower() else 500
                    self._send_json(code, {"error": str(exc)})
                return
            if path.startswith("/v1/"):
                code, hdrs, raw = supervisor.proxy_v1("POST", self.path, body, dict(self.headers))
                self._send(code, hdrs.get("Content-Type", "application/json"), raw)
                return
            self._send_json(404, {"error": f"unknown endpoint {path}"})

    return _ControlHTTPServer((supervisor.host, supervisor.port), Handler)


def _control_base(api_base: str) -> str:
    b = api_base.rstrip("/")
    return b[:-3] if b.endswith("/v1") else b


def _http_json(method: str, url: str, timeout: float = 15.0) -> dict[str, Any]:
    req = urllib.request.Request(url, data=b"{}" if method == "POST" else None, method=method, headers={"Content-Type": "application/json"})
    with _opener_for(url).open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def server_status(api_base: str) -> dict[str, Any]:
    """Query `/v1/models` if live, or fall back to `/api/state` when paused."""
    base = _control_base(api_base)
    models_url = f"{base}/v1/models"
    opener = _opener_for(models_url)
    try:
        with opener.open(models_url, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 503:
            return _http_json("GET", f"{base}/api/state", timeout=5)
        raise


def ask_once(
    prompt: str,
    *,
    api_base: str,
    model_id: str,
    system: str = "You are a concise, accurate assistant.",
    temp: float = 0.0,
    max_tokens: int = 1024,
    as_json: bool = False,
) -> str:
    backend = lr.OpenAiCompatBackend(api_base, model_id)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    raw, _ = backend.generate_json(messages, temp=temp, max_tokens=max_tokens, seed=42)
    if as_json:
        return json.dumps(lr.extract_json_object(raw), ensure_ascii=False, indent=2)
    return raw


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Shared Apple Silicon MLX local LLM server, supervisor & UI.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_srv = sub.add_parser("serve", help="Start shared supervisor + web UI + mlx_lm.server")
    p_srv.add_argument("--model-id", default=lr.DEFAULT_MODEL_ID)
    p_srv.add_argument("--host", default=DEFAULT_HOST)
    p_srv.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_srv.add_argument("--worker-port", type=int, default=DEFAULT_WORKER_PORT)
    p_srv.add_argument("--max-tokens", type=int, default=2048)
    p_srv.add_argument("--start-paused", action="store_true", help="Launch UI without loading 19 GB weights until Resumed")

    for name, help_txt in (("status", "Query running server /v1/models or /api/state"), ("pause", "Pause worker and free RAM"), ("resume", "Resume worker and load model"), ("ui", "Print control console URL")):
        p = sub.add_parser(name, help=help_txt)
        p.add_argument("--api-base", default=f"http://{DEFAULT_HOST}:{DEFAULT_PORT}/v1")

    p_ask = sub.add_parser("ask", help="One-shot cheap prompt against the shared server")
    p_ask.add_argument("prompt", help="Prompt text")
    p_ask.add_argument("--system", default="You are a concise, accurate assistant.")
    p_ask.add_argument("--api-base", default=f"http://{DEFAULT_HOST}:{DEFAULT_PORT}/v1")
    p_ask.add_argument("--model-id", default=lr.DEFAULT_MODEL_ID)
    p_ask.add_argument("--temp", type=float, default=0.0)
    p_ask.add_argument("--max-tokens", type=int, default=1024)
    p_ask.add_argument("--json", action="store_true", help="Extract & pretty-print JSON response")

    p_ld = sub.add_parser("print-launchd", help="Print macOS LaunchAgent plist template")
    p_ld.add_argument("--model-id", default=lr.DEFAULT_MODEL_ID)
    p_ld.add_argument("--host", default=DEFAULT_HOST)
    p_ld.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_ld.add_argument("--worker-port", type=int, default=DEFAULT_WORKER_PORT)

    args = ap.parse_args(argv)
    if args.cmd == "serve":
        snap = lr.local_snapshot_path(args.model_id)
        if snap is None:
            print(f"ERROR: {args.model_id!r} is not cached locally yet.\nRun: hf download {args.model_id}", file=sys.stderr)
            return 2
        sup = LocalLlmSupervisor(
            model_id=args.model_id,
            model_path=snap,
            host=args.host,
            port=args.port,
            worker_port=args.worker_port,
            max_tokens=args.max_tokens,
        )
        srv = make_control_server(sup)
        if not args.start_paused:
            sup.start()
        print(f"Control UI & OpenAI API listening on http://{args.host}:{args.port} (worker :{args.worker_port})", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            sup.pause()
            srv.shutdown()
            srv.server_close()
        return 0

    if args.cmd == "status":
        print(json.dumps(server_status(args.api_base), indent=2))
        return 0
    if args.cmd == "pause":
        print(json.dumps(_http_json("POST", f"{_control_base(args.api_base)}/api/pause"), indent=2))
        return 0
    if args.cmd == "resume":
        print(json.dumps(_http_json("POST", f"{_control_base(args.api_base)}/api/resume"), indent=2))
        return 0
    if args.cmd == "ui":
        print(_control_base(args.api_base) + "/")
        return 0

    if args.cmd == "ask":
        print(
            ask_once(
                args.prompt,
                api_base=args.api_base,
                model_id=args.model_id,
                system=args.system,
                temp=args.temp,
                max_tokens=args.max_tokens,
                as_json=args.json,
            )
        )
        return 0

    if args.cmd == "print-launchd":
        snap = lr.local_snapshot_path(args.model_id) or Path(f"~/.cache/huggingface/hub/{args.model_id}")
        print(launchd_plist_xml(snap, host=args.host, port=args.port, worker_port=args.worker_port), end="")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

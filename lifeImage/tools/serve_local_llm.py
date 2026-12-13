"""Shared Apple Silicon MLX OpenAI-compatible server & CLI for all local workflows.

Runs ONE resident instance of `mlx-community/Qwen3.6-35B-A3B-4bit` on `http://127.0.0.1:8080/v1`
so `local_loop.py --backend server`, `local_runner.py --api-base ...`, scripts, and other
local agents/workflows can share the same 19 GB model weights without reloading.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import local_runner as lr

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8080
DEFAULT_PROMPT_CACHE_BYTES = 2 * 1024 ** 3  # 2 GiB cap keeps peak <= ~22 GB on 32 GB M1 Pro
VENV_BIN = Path(sys.executable).parent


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
    log_dir: Path | None = None,
    server_bin: Path | None = None,
) -> str:
    """Return a ready-to-save macOS LaunchAgent XML plist for `com.benefuture.local-llm`."""
    cmd = build_server_cmd(model_path, host=host, port=port, server_bin=server_bin)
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


def server_status(api_base: str) -> dict:
    url = f"{api_base.rstrip('/')}/models"
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]"))
        else urllib.request.build_opener()
    )
    with opener.open(url, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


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
    ap = argparse.ArgumentParser(description="Shared Apple Silicon MLX local LLM server & CLI.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_srv = sub.add_parser("serve", help="Start shared OpenAI-compatible mlx_lm.server")
    p_srv.add_argument("--model-id", default=lr.DEFAULT_MODEL_ID)
    p_srv.add_argument("--host", default=DEFAULT_HOST)
    p_srv.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_srv.add_argument("--max-tokens", type=int, default=2048)

    p_st = sub.add_parser("status", help="Query running server /v1/models")
    p_st.add_argument("--api-base", default=f"http://{DEFAULT_HOST}:{DEFAULT_PORT}/v1")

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

    args = ap.parse_args(argv)
    if args.cmd == "serve":
        snap = lr.local_snapshot_path(args.model_id)
        if snap is None:
            print(
                f"ERROR: {args.model_id!r} is not cached locally yet.\n"
                f"Run in Terminal: hf download {args.model_id}",
                file=sys.stderr,
            )
            return 2
        cmd = build_server_cmd(snap, host=args.host, port=args.port, max_tokens=args.max_tokens)
        env = dict(os.environ, HF_HUB_OFFLINE="1")
        return subprocess.call(cmd, env=env)

    if args.cmd == "status":
        print(json.dumps(server_status(args.api_base), indent=2))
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
        print(launchd_plist_xml(snap, host=args.host, port=args.port), end="")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

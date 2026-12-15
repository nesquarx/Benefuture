#!/usr/bin/env python3
"""Manage the detached macOS `launchd` LaunchAgent for the Life Image grow loop.

Mirrors `com.benefuture.local-llm`: runs `tools/local_loop.py --daemon` under
`launchd` (PPID=1) so Antigravity quits, restarts, or sign-outs never cancel it.
Configures `KeepAlive = {"SuccessfulExit": False}` so `launchd` automatically
restarts on crashes/reboots, yet stops cleanly when `--stop-at-total`,
`--stop-after-added`, or a milestone pause exits `0`.
"""
from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bank_v4_overlay as b4o

LABEL = "com.benefuture.lifeimage-loop"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOOP_DIR = ROOT / "data" / "library" / "local_loop"
LOG_PATH = LOOP_DIR / "grow_daemon.out.log"
LOG_ERR_PATH = LOOP_DIR / "grow_daemon.err.log"
VENV_PYTHON = Path("/Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python")
DEFAULT_API_BASE = "http://127.0.0.1:8080/v1"


def _resolve_python_bin() -> str:
    if VENV_PYTHON.exists():
        return str(VENV_PYTHON)
    return sys.executable


def _gui_domain() -> str:
    return f"gui/{os.getuid()}"


def build_plist(
    *,
    stop_at_total: int = 0,
    stop_after_added: int = 0,
    milestone_every: int = 500,
    retrain_every: int = 5,
    sleep_seconds: int = 2,
    api_base: str = DEFAULT_API_BASE,
    python_bin: str | None = None,
    root: Path = ROOT,
    loop_dir: Path = LOOP_DIR,
    log_path: Path = LOG_PATH,
    err_log_path: Path = LOG_ERR_PATH,
) -> dict[str, Any]:
    """Return the LaunchAgent plist dict for `com.benefuture.lifeimage-loop`."""
    py = python_bin or _resolve_python_bin()
    prog_args = [
        py,
        "-u",
        str(Path(root) / "tools" / "local_loop.py"),
        "--backend",
        "server",
        "--api-base",
        str(api_base),
        "--loop-dir",
        str(loop_dir),
        "--daemon",
        "--sleep-seconds",
        str(int(sleep_seconds)),
        "--retrain-every",
        str(int(retrain_every)),
        "--milestone-every",
        str(int(milestone_every)),
    ]
    if int(stop_at_total) > 0:
        prog_args.extend(["--stop-at-total", str(int(stop_at_total))])
    if int(stop_after_added) > 0:
        prog_args.extend(["--stop-after-added", str(int(stop_after_added))])

    return {
        "Label": LABEL,
        "ProgramArguments": prog_args,
        "EnvironmentVariables": {
            "HF_HUB_OFFLINE": "1",
            "PYTHONUNBUFFERED": "1",
            "PATH": "/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin",
        },
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 15,
        "StandardOutPath": str(log_path),
        "StandardErrorPath": str(err_log_path),
    }


def _launchctl_list_entry(label: str = LABEL) -> dict[str, Any]:
    proc = subprocess.run(
        ["launchctl", "list", label],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {"loaded": False, "running": False, "pid": None, "last_exit_status": None}

    out = proc.stdout or ""
    pid: int | None = None
    last_exit: int | None = None
    m_pid = re.search(r'"PID"\s*=\s*(\d+)\s*;', out)
    if m_pid:
        pid = int(m_pid.group(1))
    m_exit = re.search(r'"LastExitStatus"\s*=\s*(\d+)\s*;', out)
    if m_exit:
        last_exit = int(m_exit.group(1))

    ppid: int | None = None
    if pid is not None:
        ps_p = subprocess.run(
            ["ps", "-o", "ppid=", "-p", str(pid)],
            capture_output=True,
            text=True,
            check=False,
        )
        if ps_p.returncode == 0 and ps_p.stdout.strip().isdigit():
            ppid = int(ps_p.stdout.strip())

    return {
        "loaded": True,
        "running": pid is not None,
        "pid": pid,
        "ppid": ppid,
        "last_exit_status": last_exit,
    }


def _extract_flag_from_plist(plist_path: Path, flag: str) -> str | None:
    if not plist_path.exists():
        return None
    try:
        data = plistlib.loads(plist_path.read_bytes())
        args = [str(x) for x in (data.get("ProgramArguments") or [])]
        for idx, tok in enumerate(args):
            if tok == flag and idx + 1 < len(args):
                return args[idx + 1]
    except Exception:
        return None
    return None


def _tail_lines(path: Path, n: int = 8) -> list[str]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[-n:] if n > 0 else lines


def get_status(
    *,
    root: Path = ROOT,
    loop_dir: Path = LOOP_DIR,
    plist_path: Path = PLIST_PATH,
    log_path: Path = LOG_PATH,
    tail_n: int = 8,
) -> dict[str, Any]:
    lc = _launchctl_list_entry(LABEL)
    st_path = Path(loop_dir) / "state.json"
    st = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}
    bank_base = len(b4o.load_bank_v4_effective(root, loop_dir))
    cands = int(st.get("candidate_events_count", 0))
    sf = int(st.get("drafted_events_count", 0))
    return {
        "label": LABEL,
        "plist_path": str(plist_path),
        "launchd": lc,
        "stop_at_total": _extract_flag_from_plist(plist_path, "--stop-at-total"),
        "stop_after_added": _extract_flag_from_plist(plist_path, "--stop-after-added"),
        "state": {
            "cycle": st.get("cycle"),
            "bank_v4_effective": bank_base,
            "drafted_sf_events": sf,
            "candidate_events_local": cands,
            "total_bank_plus_local": bank_base + sf + cands,
            "agreed_proposals_count": st.get("agreed_proposals_count"),
            "milestone_next": st.get("milestone_next"),
            "paused_for_review": st.get("paused_for_review"),
            "pending_milestone": st.get("pending_milestone"),
            "last_cycle_at": st.get("last_cycle_at"),
        },
        "log_path": str(log_path),
        "log_tail": _tail_lines(log_path, tail_n),
    }


def _bootout(plist_path: Path = PLIST_PATH) -> None:
    subprocess.run(
        ["launchctl", "bootout", f"{_gui_domain()}/{LABEL}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if plist_path.exists():
        subprocess.run(
            ["launchctl", "bootout", _gui_domain(), str(plist_path)],
            capture_output=True,
            text=True,
            check=False,
        )


def start_daemon(
    *,
    stop_at_total: int = 0,
    stop_after_added: int = 0,
    milestone_every: int = 500,
    retrain_every: int = 5,
    sleep_seconds: int = 2,
    api_base: str = DEFAULT_API_BASE,
    clean_stale_cycle: bool = True,
) -> dict[str, Any]:
    LOOP_DIR.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)

    _bootout(PLIST_PATH)

    if clean_stale_cycle:
        st_path = LOOP_DIR / "state.json"
        if st_path.exists():
            st = json.loads(st_path.read_text(encoding="utf-8"))
            next_cdir = LOOP_DIR / "cycles" / f"cycle_{int(st.get('cycle', 0)) + 1:04d}"
            if next_cdir.exists() and not (next_cdir / "summary.json").exists():
                shutil.rmtree(next_cdir, ignore_errors=True)

    plist_obj = build_plist(
        stop_at_total=stop_at_total,
        stop_after_added=stop_after_added,
        milestone_every=milestone_every,
        retrain_every=retrain_every,
        sleep_seconds=sleep_seconds,
        api_base=api_base,
    )
    PLIST_PATH.write_bytes(plistlib.dumps(plist_obj))

    boot = subprocess.run(
        ["launchctl", "bootstrap", _gui_domain(), str(PLIST_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    if boot.returncode != 0:
        load_p = subprocess.run(
            ["launchctl", "load", "-w", str(PLIST_PATH)],
            capture_output=True,
            text=True,
            check=False,
        )
        if load_p.returncode != 0:
            raise RuntimeError(
                f"launchctl bootstrap failed ({boot.returncode}: {boot.stderr.strip()}) "
                f"and load failed ({load_p.returncode}: {load_p.stderr.strip()})"
            )

    time.sleep(1.5)
    return get_status()


def stop_daemon() -> dict[str, Any]:
    _bootout(PLIST_PATH)
    time.sleep(0.5)
    return get_status()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Manage detached launchd daemon com.benefuture.lifeimage-loop.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_start = sub.add_parser("start", help="Install/reload plist and start launchd daemon")
    p_start.add_argument("--stop-at-total", type=int, default=0)
    p_start.add_argument("--stop-after-added", type=int, default=0)
    p_start.add_argument("--milestone-every", type=int, default=500)
    p_start.add_argument("--retrain-every", type=int, default=5)
    p_start.add_argument("--sleep-seconds", type=int, default=2)
    p_start.add_argument("--api-base", default=DEFAULT_API_BASE)

    sub.add_parser("stop", help="Stop and unload the launchd daemon")
    p_status = sub.add_parser("status", help="Inspect launchd daemon & bank status")
    p_status.add_argument("-n", "--tail", type=int, default=8)

    p_logs = sub.add_parser("logs", help="Print last N lines of grow_daemon.log")
    p_logs.add_argument("-n", "--lines", type=int, default=40)

    args = ap.parse_args(argv)
    if args.cmd == "start":
        res = start_daemon(
            stop_at_total=args.stop_at_total,
            stop_after_added=args.stop_after_added,
            milestone_every=args.milestone_every,
            retrain_every=args.retrain_every,
            sleep_seconds=args.sleep_seconds,
            api_base=args.api_base,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "stop":
        print(json.dumps(stop_daemon(), indent=2))
        return 0
    if args.cmd == "status":
        print(json.dumps(get_status(tail_n=args.tail), indent=2))
        return 0
    if args.cmd == "logs":
        for line in _tail_lines(LOG_PATH, args.lines):
            print(line)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

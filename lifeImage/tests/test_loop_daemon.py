"""Tests for detached launchd loop daemon & hardening (`tools/loop_daemon.py`, `tools/local_loop.py`)."""
from __future__ import annotations

import fcntl
import json
import plistlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import local_loop as ll
from tools import loop_daemon as ld


def test_build_plist_valid_and_no_proxy():
    plist_obj = ld.build_plist(stop_at_total=1269, sleep_seconds=2, retrain_every=5)
    raw = plistlib.dumps(plist_obj)
    parsed = plistlib.loads(raw)

    assert parsed["Label"] == "com.benefuture.lifeimage-loop"
    assert parsed["RunAtLoad"] is True
    assert parsed["KeepAlive"] == {"SuccessfulExit": False}
    args = parsed["ProgramArguments"]
    assert "--daemon" in args
    idx = args.index("--stop-at-total")
    assert args[idx + 1] == "1269"

    env_vars = parsed["EnvironmentVariables"]
    assert env_vars["HF_HUB_OFFLINE"] == "1"
    for k in env_vars:
        assert "proxy" not in k.lower()


def test_local_loop_stop_at_total_exits_zero_immediately(tmp_path):
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    # Effective canonical bank_v4 in ROOT is >= 223; with 10 local rows total >= 233
    (loop_dir / "candidate_events_local.jsonl").write_text("", encoding="utf-8")
    (loop_dir / "state.json").write_text(
        json.dumps({"cycle": 5, "candidate_events_count": 10, "drafted_events_count": 0}),
        encoding="utf-8",
    )

    rc = ll.main([
        "--backend", "server",
        "--api-base", "http://127.0.0.1:9/unreachable",
        "--loop-dir", str(loop_dir),
        "--daemon",
        "--stop-at-total", "233",
    ])
    assert rc == 0


def test_local_loop_single_instance_lock_exits_cleanly(tmp_path, capsys):
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    lock_path = loop_dir / "grow_daemon.lock"
    with lock_path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        rc = ll.main([
            "--backend", "server",
            "--api-base", "http://127.0.0.1:9/unreachable",
            "--loop-dir", str(loop_dir),
            "--daemon",
            "--stop-at-total", "99999",
        ])
    assert rc == 0
    captured = capsys.readouterr().out
    assert "already running" in captured

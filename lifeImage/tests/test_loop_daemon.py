"""Tests for detached launchd loop daemon, GitHub token fallback, and auto-commit finalize (`tools/loop_daemon.py`, `tools/local_loop.py`)."""
from __future__ import annotations

import fcntl
import json
import plistlib
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import local_loop as ll
from tools import loop_daemon as ld


def test_build_plist_valid_and_no_proxy():
    plist_obj = ld.build_plist(stop_at_total=1269, tag="Canary +100", sleep_seconds=2, retrain_every=5)
    raw = plistlib.dumps(plist_obj)
    parsed = plistlib.loads(raw)

    assert parsed["Label"] == "com.benefuture.lifeimage-loop"
    assert "WorkingDirectory" not in parsed
    assert parsed["RunAtLoad"] is True
    assert parsed["KeepAlive"] == {"SuccessfulExit": False}
    args = parsed["ProgramArguments"]
    assert "_run-worker" in args
    assert args[args.index("--tag") + 1] == "Canary +100"
    assert args[args.index("--stop-at-total") + 1] == "1269"

    env_vars = parsed["EnvironmentVariables"]
    assert env_vars["HF_HUB_OFFLINE"] == "1"
    for k in env_vars:
        assert "proxy" not in k.lower()


def test_load_github_token_prefers_write_ghp_over_readonly(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)

    missing = tmp_path / "missing_keys.txt"
    assert ld._load_github_token(missing) is None

    kp = tmp_path / "keys.txt"
    kp.write_text(
        "# Test keys\n"
        "MGA key: mga-123456\n"
        "Github PAT fds read: github_pat_fake_read_only\n"
        "Github PAG AG: ghp_fake_write_token_12345\n",
        encoding="utf-8",
    )
    assert ld._load_github_token(kp) == "ghp_fake_write_token_12345"


def test_finalize_run_to_coordination_bare_remote_and_idempotent(tmp_path):
    bare = tmp_path / "bare.git"
    seed = tmp_path / "seed"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(seed)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(seed), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(seed), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(seed), "checkout", "-b", "main"], check=True, capture_output=True)

    (seed / "COORDINATION.md").write_text("# Coordination Log\n", encoding="utf-8")
    (seed / "tools").mkdir()
    (seed / "tools" / "check_readme_claims.py").write_text(
        "print('all 267 named theorems found')\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(seed), "add", "COORDINATION.md", "tools/check_readme_claims.py"], check=True)
    subprocess.run(["git", "-C", str(seed), "commit", "-m", "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(seed), "push", "origin", "main"], check=True, capture_output=True)
    subprocess.run(["git", "--git-dir", str(bare), "symbolic-ref", "HEAD", "refs/heads/main"], check=True)

    subprocess.run(["git", "clone", "-b", "main", str(bare), str(work)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(work), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(work), "config", "user.email", "test@example.com"], check=True)

    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    (loop_dir / "state.json").write_text(
        json.dumps({
            "cycle": 47,
            "candidate_events_count": 1023,
            "drafted_events_count": 23,
            "agreed_proposals_count": 270,
            "paused_for_review": False,
            "pending_milestone": None,
        }),
        encoding="utf-8",
    )

    res1 = ld.finalize_run_to_coordination(
        run_tag="Canary +100",
        repo_root=work,
        root=ROOT,
        loop_dir=loop_dir,
        remote="origin",
        branch="main",
        keys_path=tmp_path / "no_keys.txt",
    )
    assert res1["status"] == "pushed"
    assert res1["pushed"] is True
    assert res1["total"] == 1269
    assert res1["commit_sha"]

    # Confirm no leaked temp worktrees remain
    wt_list = subprocess.run(["git", "-C", str(work), "worktree", "list"], check=True, capture_output=True, text=True).stdout
    assert "wt-loop-coord-" not in wt_list

    # Confirm bare remote main received the COORDINATION.md commit
    coord_remote = subprocess.run(
        ["git", "--git-dir", str(bare), "show", "main:COORDINATION.md"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "Canary +100" in coord_remote
    assert "reached `1269` entries" in coord_remote

    # Idempotency check: second call returns already_finalized without creating a new commit
    rev_before = subprocess.run(["git", "--git-dir", str(bare), "rev-list", "--count", "main"], check=True, capture_output=True, text=True).stdout.strip()
    res2 = ld.finalize_run_to_coordination(
        run_tag="Canary +100",
        repo_root=work,
        root=ROOT,
        loop_dir=loop_dir,
        remote="origin",
        branch="main",
        keys_path=tmp_path / "no_keys.txt",
    )
    rev_after = subprocess.run(["git", "--git-dir", str(bare), "rev-list", "--count", "main"], check=True, capture_output=True, text=True).stdout.strip()
    assert res2["status"] == "already_finalized"
    assert rev_after == rev_before


def test_run_worker_calls_finalize_only_on_genuine_zero_exit(tmp_path):
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    (loop_dir / "state.json").write_text(
        json.dumps({"cycle": 5, "candidate_events_count": 100, "drafted_events_count": 23}),
        encoding="utf-8",
    )

    with mock.patch("tools.loop_daemon.subprocess.Popen") as popen_mock, \
         mock.patch("tools.loop_daemon.finalize_run_to_coordination") as fin_mock:
        popen_mock.return_value.wait.return_value = 1
        rc_fail = ld._run_worker(
            tag="Canary",
            api_base="http://127.0.0.1:8080/v1",
            loop_dir=loop_dir,
            sleep_seconds=2,
            retrain_every=5,
            milestone_every=500,
            stop_at_total=300,
            stop_after_added=0,
            root=ROOT,
            repo_root=tmp_path,
        )
        assert rc_fail == 1
        fin_mock.assert_not_called()

        # Simulate genuine target hit (223 + 23 + 100 = 346 >= 300)
        popen_mock.return_value.wait.return_value = 0
        fin_mock.return_value = {"status": "pushed", "pushed": True}
        rc_ok = ld._run_worker(
            tag="Canary",
            api_base="http://127.0.0.1:8080/v1",
            loop_dir=loop_dir,
            sleep_seconds=2,
            retrain_every=5,
            milestone_every=500,
            stop_at_total=300,
            stop_after_added=0,
            root=ROOT,
            repo_root=tmp_path,
        )
        assert rc_ok == 0
        fin_mock.assert_called_once()


def test_local_loop_stop_at_total_exits_zero_immediately(tmp_path):
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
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


def test_run_cycle_with_backend_resumes_incomplete_manifest(tmp_path):
    loop_dir = tmp_path / "loop"
    cdir = loop_dir / "cycles" / "cycle_0006"
    cdir.mkdir(parents=True)
    (loop_dir / "state.json").write_text(
        json.dumps({"cycle": 5, "candidate_events_count": 10, "drafted_events_count": 0}),
        encoding="utf-8",
    )
    manifest = {
        "cycle": 6,
        "paths": {"dre_v0": None, "dre_v1": None, "sf_draft": None, "rel_judge": None, "rarity_v0": None, "rarity_v1": None},
    }
    (cdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (cdir / "marker.txt").write_text("keep_me", encoding="utf-8")

    with mock.patch("tools.local_loop.prepare_cycle") as prep_mock, \
         mock.patch("tools.local_loop.ingest_cycle") as ing_mock:
        prep_mock.side_effect = AssertionError("should resume existing manifest rather than calling prepare_cycle")
        ing_mock.return_value = {"cycle": 6, "resumed_ok": True}
        res = ll.run_cycle_with_backend(
            backend=None,
            root=ROOT,
            loop_dir=loop_dir,
            run_profiles=False,
        )
    assert res["resumed_ok"] is True
    assert (cdir / "marker.txt").exists()
    ing_mock.assert_called_once()

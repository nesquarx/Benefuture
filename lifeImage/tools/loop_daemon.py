#!/usr/bin/env python3
"""Manage the detached macOS `launchd` LaunchAgent for the Life Image grow loop.

Runs under `launchd` (`PPID = 1`, mirroring `com.benefuture.local-llm`) via a
`_run-worker` supervisor that:
1. Launches `tools/local_loop.py --daemon` completely independent of Antigravity.
2. Uses `KeepAlive = {"SuccessfulExit": False}` so crashes/reboots auto-restart
   without committing partial work.
3. On genuine target/milestone completion (exit `0` at `--stop-at-total`,
   `--stop-after-added`, or milestone pause), automatically appends a single
   summary line to `COORDINATION.md`, verifies `tools/check_readme_claims.py`,
   commits, and pushes `origin/main` cleanly via a detached temp worktree.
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
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bank_v4_overlay as b4o

LABEL = "com.benefuture.lifeimage-loop"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOOP_DIR = ROOT / "data" / "library" / "local_loop"
LOG_PATH = LOOP_DIR / "grow_daemon.out.log"
LOG_ERR_PATH = LOOP_DIR / "grow_daemon.err.log"
FINALIZE_RECORD_PATH = LOOP_DIR / "last_finalized_run.json"
DEFAULT_KEYS_PATH = Path.home() / "Downloads" / "keys.txt"
VENV_PYTHON = Path("/Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python")
DEFAULT_API_BASE = "http://127.0.0.1:8080/v1"


def _resolve_python_bin() -> str:
    if VENV_PYTHON.exists():
        return str(VENV_PYTHON)
    return sys.executable


def _gui_domain() -> str:
    return f"gui/{os.getuid()}"


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k.lower() not in ("http_proxy", "https_proxy", "all_proxy", "no_proxy")
    }
    env.setdefault("HF_HUB_OFFLINE", "1")
    env.setdefault("PYTHONUNBUFFERED", "1")
    if extra:
        env.update(extra)
    return env


def _default_tag(stop_at_total: int, stop_after_added: int, milestone_every: int) -> str:
    if int(stop_at_total) > 0:
        return f"total-{int(stop_at_total)}"
    if int(stop_after_added) > 0:
        return f"plus-{int(stop_after_added)}"
    return f"milestone-{int(milestone_every)}"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _load_github_token(keys_path: Path = DEFAULT_KEYS_PATH) -> str | None:
    """Resolve GitHub PAT from env or `~/Downloads/keys.txt`, preferring non-read `ghp_` tokens."""
    env_tok = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if env_tok:
        return env_tok
    kp = Path(keys_path)
    try:
        if not kp.exists():
            return None
        lines = kp.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    b1: list[str] = []
    b2: list[str] = []
    b3: list[str] = []
    b4: list[str] = []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if "=" in s:
            k, v = s.split("=", 1)
        elif ":" in s:
            k, v = s.split(":", 1)
        else:
            k, v = "", s
        kl = k.strip().lower()
        val = v.strip()
        if not val:
            continue
        if "github" in kl and "read" not in kl and val.startswith("ghp_"):
            b1.append(val)
        elif val.startswith("ghp_"):
            b2.append(val)
        elif "github" in kl and "read" not in kl and val.startswith("github_pat_"):
            b3.append(val)
        elif "github" in kl and val.startswith("github_pat_"):
            b4.append(val)
    for bucket in (b1, b2, b3, b4):
        if bucket:
            return bucket[0]
    return None


def _redact(text: str, secret: str | None) -> str:
    if secret and text:
        return text.replace(secret, "***")
    return text


def _run_git(
    cmd: list[str],
    *,
    env: dict[str, str],
    token: str | None = None,
    cwd: Path | None = None,
    allow_askpass: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run git non-interactively, falling back to ephemeral `GIT_ASKPASS` with `token` if needed."""
    base_env = dict(env)
    base_env["GIT_TERMINAL_PROMPT"] = "0"
    res = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=base_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode == 0 or not allow_askpass or not token:
        return subprocess.CompletedProcess(
            res.args,
            res.returncode,
            stdout=_redact(res.stdout, token),
            stderr=_redact(res.stderr, token),
        )

    ask_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False, encoding="utf-8") as tf:
            tf.write(
                "#!/bin/sh\n"
                "case \"$1\" in\n"
                "  *Username*|*username*) printf '%s\\n' \"x-access-token\" ;;\n"
                "  *) printf '%s\\n' \"$LOOP_GH_TOKEN\" ;;\n"
                "esac\n"
            )
            ask_path = Path(tf.name)
        os.chmod(ask_path, 0o700)
        ask_env = dict(base_env)
        ask_env["GIT_ASKPASS"] = str(ask_path)
        ask_env["LOOP_GH_TOKEN"] = token
        res2 = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=ask_env,
            capture_output=True,
            text=True,
            check=False,
        )
        return subprocess.CompletedProcess(
            res2.args,
            res2.returncode,
            stdout=_redact(res2.stdout, token),
            stderr=_redact(res2.stderr, token),
        )
    finally:
        if ask_path is not None:
            try:
                ask_path.unlink(missing_ok=True)
            except OSError:
                pass


def build_plist(
    *,
    tag: str = "",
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
    eff_tag = tag or _default_tag(stop_at_total, stop_after_added, milestone_every)
    prog_args = [
        py,
        "-u",
        str(Path(root) / "tools" / "loop_daemon.py"),
        "_run-worker",
        "--tag",
        str(eff_tag),
        "--api-base",
        str(api_base),
        "--loop-dir",
        str(loop_dir),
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


def finalize_run_to_coordination(
    *,
    run_tag: str = "grow-loop",
    repo_root: Path = REPO_ROOT,
    root: Path = ROOT,
    loop_dir: Path = LOOP_DIR,
    remote: str = "origin",
    branch: str = "main",
    keys_path: Path = DEFAULT_KEYS_PATH,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Commit & push a single completion bullet to `COORDINATION.md` on `origin/main`."""
    root = Path(root)
    repo_root = Path(repo_root)
    loop_dir = Path(loop_dir)
    st_path = loop_dir / "state.json"
    st = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}

    cycle = int(st.get("cycle", 0))
    bank_v4 = len(b4o.load_bank_v4_effective(root, loop_dir))
    drafted_sf = int(st.get("drafted_events_count", 0))
    candidate_events = int(st.get("candidate_events_count", 0))
    total = bank_v4 + drafted_sf + candidate_events
    agreed_proposals = int(st.get("agreed_proposals_count", 0))
    paused_for_review = bool(st.get("paused_for_review"))
    pending_milestone = st.get("pending_milestone")

    run_key = f"{run_tag}|c{cycle}|t{total}|m{pending_milestone}"
    rec_path = loop_dir / "last_finalized_run.json"
    if not dry_run and rec_path.exists():
        try:
            prev = json.loads(rec_path.read_text(encoding="utf-8"))
            if prev.get("run_key") == run_key and prev.get("pushed") is True:
                return {**prev, "status": "already_finalized"}
        except Exception:
            pass

    line = (
        f"- **{_utc_stamp()} · Autonomous Loop Finished (`{run_tag}`):** "
        f"reached `{total}` entries (`{bank_v4}` `bank_v4` + `{drafted_sf}` `drafted_sf` + "
        f"`{candidate_events}` `candidate_events_local`, cycle `{cycle}`, "
        f"`{agreed_proposals}` agreed proposals, `paused_for_review={str(paused_for_review).lower()}`, "
        f"`pending_milestone={pending_milestone}`) — ready for quality audit."
    )

    if dry_run:
        return {
            "status": "dry_run",
            "run_key": run_key,
            "run_tag": run_tag,
            "cycle": cycle,
            "total": total,
            "line": line,
        }

    git_env = _clean_env()
    gh_token = _load_github_token(keys_path)
    last_err = ""
    for attempt in range(2):
        wt_dir = Path(tempfile.gettempdir()) / f"wt-loop-coord-{os.getpid()}-{int(time.time())}-{attempt}"
        try:
            fetch = _run_git(
                ["git", "-C", str(repo_root), "fetch", remote, branch],
                env=git_env,
                token=gh_token,
                allow_askpass=True,
            )
            if fetch.returncode != 0:
                raise RuntimeError(f"git fetch failed: {fetch.stderr.strip()}")

            add_wt = _run_git(
                ["git", "-C", str(repo_root), "worktree", "add", "--detach", str(wt_dir), f"{remote}/{branch}"],
                env=git_env,
                token=gh_token,
            )
            if add_wt.returncode != 0:
                raise RuntimeError(f"git worktree add failed: {add_wt.stderr.strip()}")

            coord_p = wt_dir / "COORDINATION.md"
            existing = coord_p.read_text(encoding="utf-8") if coord_p.exists() else ""
            sep = "" if (not existing or existing.endswith("\n")) else "\n"
            coord_p.write_text(f"{existing}{sep}{line}\n", encoding="utf-8")

            claims_script = wt_dir / "tools" / "check_readme_claims.py"
            if claims_script.exists():
                chk = subprocess.run(
                    [sys.executable, str(claims_script)],
                    cwd=str(wt_dir),
                    env=git_env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if chk.returncode != 0:
                    raise RuntimeError(f"check_readme_claims failed: {chk.stdout.strip()} {chk.stderr.strip()}")

            for cmd, needs_auth in (
                (["git", "-C", str(wt_dir), "add", "COORDINATION.md"], False),
                (
                    [
                        "git",
                        "-C",
                        str(wt_dir),
                        "commit",
                        "-m",
                        f"coordination: lifeImage loop finished ({run_tag}: {total} entries, cycle {cycle})",
                    ],
                    False,
                ),
                (["git", "-C", str(wt_dir), "push", remote, f"HEAD:refs/heads/{branch}"], True),
            ):
                res_cmd = _run_git(cmd, env=git_env, token=gh_token, allow_askpass=needs_auth)
                if res_cmd.returncode != 0:
                    raise RuntimeError(f"{' '.join(cmd)} failed: {res_cmd.stderr.strip()}")

            sha_p = subprocess.run(
                ["git", "-C", str(wt_dir), "rev-parse", "--short", "HEAD"],
                env=git_env,
                capture_output=True,
                text=True,
                check=False,
            )
            commit_sha = sha_p.stdout.strip()
            record = {
                "status": "pushed",
                "pushed": True,
                "run_key": run_key,
                "run_tag": run_tag,
                "cycle": cycle,
                "total": total,
                "commit_sha": commit_sha,
                "finalized_at": _utc_stamp(),
                "line": line,
            }
            _atomic_write_json(rec_path, record)
            return record
        except Exception as exc:
            last_err = _redact(f"{type(exc).__name__}: {exc}", gh_token)
        finally:
            rm_wt = subprocess.run(
                ["git", "-C", str(repo_root), "worktree", "remove", "--force", str(wt_dir)],
                env=git_env,
                capture_output=True,
                text=True,
                check=False,
            )
            if rm_wt.returncode != 0 and wt_dir.exists():
                shutil.rmtree(wt_dir, ignore_errors=True)
                subprocess.run(
                    ["git", "-C", str(repo_root), "worktree", "prune"],
                    env=git_env,
                    capture_output=True,
                    text=True,
                    check=False,
                )

    err_record = {
        "status": "failed",
        "pushed": False,
        "run_key": run_key,
        "run_tag": run_tag,
        "cycle": cycle,
        "total": total,
        "error": last_err,
        "finalized_at": _utc_stamp(),
        "line": line,
    }
    _atomic_write_json(rec_path, err_record)
    return err_record


def _run_worker(
    *,
    tag: str,
    api_base: str,
    loop_dir: Path,
    sleep_seconds: int,
    retrain_every: int,
    milestone_every: int,
    stop_at_total: int,
    stop_after_added: int,
    python_bin: str | None = None,
    root: Path = ROOT,
    repo_root: Path = REPO_ROOT,
) -> int:
    """Supervise `tools/local_loop.py --daemon` and finalize to `COORDINATION.md` on target/milestone finish."""
    py = python_bin or _resolve_python_bin()
    loop_dir = Path(loop_dir)
    st_path = loop_dir / "state.json"
    st_start = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}
    bank_base = len(b4o.load_bank_v4_effective(root, loop_dir))
    start_total = bank_base + int(st_start.get("drafted_events_count", 0)) + int(st_start.get("candidate_events_count", 0))

    cmd = [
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
        cmd.extend(["--stop-at-total", str(int(stop_at_total))])
    if int(stop_after_added) > 0:
        cmd.extend(["--stop-after-added", str(int(stop_after_added))])

    proc = subprocess.Popen(cmd, env=_clean_env())
    rc = proc.wait()
    if rc != 0:
        print(f"[{_utc_stamp()}] local_loop.py exited non-zero ({rc}); skipping COORDINATION.md finalize.", flush=True)
        return rc

    st_end = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}
    end_total = bank_base + int(st_end.get("drafted_events_count", 0)) + int(st_end.get("candidate_events_count", 0))
    hit_total = int(stop_at_total) > 0 and end_total >= int(stop_at_total)
    hit_delta = int(stop_after_added) > 0 and (end_total - start_total) >= int(stop_after_added)
    hit_milestone = bool(st_end.get("paused_for_review"))
    if not (hit_total or hit_delta or hit_milestone):
        print(
            f"[{_utc_stamp()}] local_loop.py exited 0 without target/milestone completion "
            f"(likely duplicate lock); skipping COORDINATION.md finalize.",
            flush=True,
        )
        return 0

    fin = finalize_run_to_coordination(
        run_tag=tag,
        repo_root=repo_root,
        root=root,
        loop_dir=loop_dir,
    )
    print(f"FINALIZED_TO_COORDINATION: {json.dumps(fin, sort_keys=True)}", flush=True)
    return 0 if fin.get("status") in ("pushed", "already_finalized") else 1


def _launchctl_list_entry(label: str = LABEL) -> dict[str, Any]:
    proc = subprocess.run(
        ["launchctl", "list", label],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {"loaded": False, "running": False, "pid": None, "ppid": None, "last_exit_status": None}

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
    rec_path = Path(loop_dir) / "last_finalized_run.json"
    last_fin = json.loads(rec_path.read_text(encoding="utf-8")) if rec_path.exists() else None
    bank_base = len(b4o.load_bank_v4_effective(root, loop_dir))
    cands = int(st.get("candidate_events_count", 0))
    sf = int(st.get("drafted_events_count", 0))
    return {
        "label": LABEL,
        "plist_path": str(plist_path),
        "launchd": lc,
        "run_tag": _extract_flag_from_plist(plist_path, "--tag"),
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
        "last_finalized_run": last_fin,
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
    tag: str = "",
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
    time.sleep(0.5)

    if clean_stale_cycle:
        st_path = LOOP_DIR / "state.json"
        if st_path.exists():
            st = json.loads(st_path.read_text(encoding="utf-8"))
            next_cdir = LOOP_DIR / "cycles" / f"cycle_{int(st.get('cycle', 0)) + 1:04d}"
            if next_cdir.exists() and not (next_cdir / "summary.json").exists():
                shutil.rmtree(next_cdir, ignore_errors=True)

    plist_obj = build_plist(
        tag=tag,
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

    def _add_run_flags(p: argparse.ArgumentParser) -> None:
        p.add_argument("--tag", default="", help="Label for COORDINATION.md commit when finished")
        p.add_argument("--stop-at-total", type=int, default=0)
        p.add_argument("--stop-after-added", type=int, default=0)
        p.add_argument("--milestone-every", type=int, default=500)
        p.add_argument("--retrain-every", type=int, default=5)
        p.add_argument("--sleep-seconds", type=int, default=2)
        p.add_argument("--api-base", default=DEFAULT_API_BASE)
        p.add_argument("--loop-dir", type=Path, default=LOOP_DIR)

    p_start = sub.add_parser("start", help="Install/reload plist and start launchd daemon")
    _add_run_flags(p_start)

    p_worker = sub.add_parser("_run-worker", help="Internal supervisor invoked by launchd")
    _add_run_flags(p_worker)

    p_fin = sub.add_parser("finalize", help="Append finish summary line to COORDINATION.md & push")
    p_fin.add_argument("--tag", default="manual-finalize")
    p_fin.add_argument("--dry-run", action="store_true")

    sub.add_parser("stop", help="Stop and unload the launchd daemon")
    p_status = sub.add_parser("status", help="Inspect launchd daemon & bank status")
    p_status.add_argument("-n", "--tail", type=int, default=8)

    p_logs = sub.add_parser("logs", help="Print last N lines of grow_daemon logs")
    p_logs.add_argument("-n", "--lines", type=int, default=40)
    p_logs.add_argument("--err", action="store_true", help="Show stderr log instead of stdout log")
    p_logs.add_argument("--both", action="store_true", help="Show both stdout and stderr logs")

    args = ap.parse_args(argv)
    if args.cmd == "start":
        res = start_daemon(
            tag=args.tag,
            stop_at_total=args.stop_at_total,
            stop_after_added=args.stop_after_added,
            milestone_every=args.milestone_every,
            retrain_every=args.retrain_every,
            sleep_seconds=args.sleep_seconds,
            api_base=args.api_base,
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "_run-worker":
        eff_tag = args.tag or _default_tag(args.stop_at_total, args.stop_after_added, args.milestone_every)
        return _run_worker(
            tag=eff_tag,
            api_base=args.api_base,
            loop_dir=args.loop_dir,
            sleep_seconds=args.sleep_seconds,
            retrain_every=args.retrain_every,
            milestone_every=args.milestone_every,
            stop_at_total=args.stop_at_total,
            stop_after_added=args.stop_after_added,
        )
    if args.cmd == "finalize":
        print(json.dumps(finalize_run_to_coordination(run_tag=args.tag, dry_run=args.dry_run), indent=2))
        return 0
    if args.cmd == "stop":
        print(json.dumps(stop_daemon(), indent=2))
        return 0
    if args.cmd == "status":
        print(json.dumps(get_status(tail_n=args.tail), indent=2))
        return 0
    if args.cmd == "logs":
        if args.both:
            print("=== STDOUT (grow_daemon.out.log) ===")
            for line in _tail_lines(LOG_PATH, args.lines):
                print(line)
            print("=== STDERR (grow_daemon.err.log) ===")
            for line in _tail_lines(LOG_ERR_PATH, args.lines):
                print(line)
        elif args.err:
            for line in _tail_lines(LOG_ERR_PATH, args.lines):
                print(line)
        else:
            for line in _tail_lines(LOG_PATH, args.lines):
                print(line)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

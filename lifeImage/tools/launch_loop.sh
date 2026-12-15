#!/usr/bin/env bash
# Standalone launch script for the Life Image grow loop (independent of Antigravity).
# Installs/reloads launchd LaunchAgent `com.benefuture.lifeimage-loop` (PPID=1) via
# `tools/loop_daemon.py _run-worker`, which auto-restarts on crashes/reboots and,
# upon clean target/milestone finish, commits & pushes a 1-line summary to `COORDINATION.md`
# on `origin/main`.
#
# Usage:
#   ./tools/launch_loop.sh --stop-at-total 1269 --tag "Canary +100"
#   ./tools/launch_loop.sh --tag "Milestone 1500"
#   ./tools/launch_loop.sh status
#   ./tools/launch_loop.sh logs -n 40
#   ./tools/launch_loop.sh stop
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY_BIN="/Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python"
if [[ ! -x "${PY_BIN}" ]]; then
  PY_BIN="$(command -v python3)"
fi

case "${1:-start}" in
  start|status|stop|logs|finalize|-h|--help)
    exec env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY HF_HUB_OFFLINE=1 \
      "${PY_BIN}" "${SCRIPT_DIR}/loop_daemon.py" "$@"
    ;;
  *)
    exec env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY HF_HUB_OFFLINE=1 \
      "${PY_BIN}" "${SCRIPT_DIR}/loop_daemon.py" start "$@"
    ;;
esac

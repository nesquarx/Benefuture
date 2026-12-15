#!/usr/bin/env bash
# Wire shared Apple Silicon Qwen3.6-35B-A3B-4bit (`http://127.0.0.1:8080/v1`)
# across Antigravity, Cursor, GitHub Copilot CLI, standard `.agents` tools,
# `~/.local/bin/local-llm`, and optionally macOS LaunchAgents.
set -euo pipefail

SKIP_LAUNCHD=0
for arg in "$@"; do
  case "${arg}" in
    --skip-launchd) SKIP_LAUNCHD=1 ;;
    -h|--help)
      echo "Usage: $0 [--skip-launchd]"
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 2
      ;;
  esac
done

VENV_PY="/Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python"
SERVE_PY="/Users/arko.sen/Desktop/BfTest/wt-local-loop/lifeImage/tools/serve_local_llm.py"
BIN_DIR="${HOME}/.local/bin"
CLI_PATH="${BIN_DIR}/local-llm"
AGENT_DIR="${HOME}/Library/LaunchAgents"
PLIST_PATH="${AGENT_DIR}/com.benefuture.local-llm.plist"

mkdir -p \
  "${BIN_DIR}" \
  "${HOME}/.gemini/config/skills/local-llm" \
  "${HOME}/.cursor/skills/local-llm" \
  "${HOME}/.agents/skills/local-llm" \
  "${HOME}/.copilot"

cat > "${CLI_PATH}" <<EOF
#!/usr/bin/env bash
exec env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY HF_HUB_OFFLINE=1 "${VENV_PY}" "${SERVE_PY}" "\$@"
EOF
chmod +x "${CLI_PATH}"

SKILL_CONTENT=$(cat <<'EOF'
---
name: local-llm
description: >-
  Use the resident free local Apple Silicon Qwen3.6-35B-A3B-4bit server
  (`http://127.0.0.1:8080/v1`) via `local-llm` or OpenAI-compatible HTTP calls
  for cheap bulk extraction, classification, summarization, drafting, and
  structured JSON subtasks instead of spending cloud API tokens.
---

# Shared Local LLM (`Qwen3.6-35B-A3B-4bit` on Apple Silicon MLX)

One resident supervisor + `mlx_lm.server` instance serves `mlx-community/Qwen3.6-35B-A3B-4bit` (`19 GB` unified memory, `enable_thinking=false`) at `http://127.0.0.1:8080/v1`, with a browser control console at `http://127.0.0.1:8080/` (Pause to free RAM / Resume / One-Shot prompt).

## When to use it

- Repetitive bulk classification, schema extraction, draft generation, text normalization, or summarization tasks.
- Local offline prototyping or high-volume batch runs where cloud token cost or latency is unnecessary.

## Quick Commands

1. **Check status or pause/resume to free RAM:**
   ```bash
   ~/.local/bin/local-llm status
   ~/.local/bin/local-llm pause    # unloads 19 GB model from RAM
   ~/.local/bin/local-llm resume   # reloads model on demand
   ```
   Control UI: `http://127.0.0.1:8080/`
2. **One-shot prompt or JSON response:**
   ```bash
   ~/.local/bin/local-llm ask "Summarize this changelog in 2 bullets"
   ~/.local/bin/local-llm ask --json "Extract {city, role} from: Maya teaches math in Pune"
   ```
3. **Start manually if offline (host or unproxied shell):**
   ```bash
   ~/.local/bin/local-llm serve
   ```
4. **OpenAI-compatible Python call (always bypass local HTTP proxies inside sandboxed shells):**
   ```python
   import json, urllib.request
   opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
   req = urllib.request.Request(
       "http://127.0.0.1:8080/v1/chat/completions",
       data=json.dumps({
           "model": "mlx-community/Qwen3.6-35B-A3B-4bit",
           "messages": [{"role": "user", "content": "Return JSON {\"ok\": true}"}],
           "temperature": 0.0,
           "max_tokens": 256,
       }).encode("utf-8"),
       headers={"Content-Type": "application/json"},
   )
   with opener.open(req, timeout=180) as r:
       print(json.loads(r.read())["choices"][0]["message"]["content"])
   ```
EOF
)

printf '%s\n' "${SKILL_CONTENT}" > "${HOME}/.gemini/config/skills/local-llm/SKILL.md"
printf '%s\n' "${SKILL_CONTENT}" > "${HOME}/.cursor/skills/local-llm/SKILL.md"
printf '%s\n' "${SKILL_CONTENT}" > "${HOME}/.agents/skills/local-llm/SKILL.md"

RULE_BLOCK=$(cat <<'EOF'
<!-- >>> local-llm >>> -->
## Shared Local LLM (`Qwen3.6-35B-A3B-4bit`)
- A shared local OpenAI-compatible Apple Silicon MLX endpoint is configured on `http://127.0.0.1:8080/v1` (model `mlx-community/Qwen3.6-35B-A3B-4bit`) with CLI wrapper `~/.local/bin/local-llm`.
- For cheap/bulk classification, extraction, drafting, or offline JSON work across any workspace, check `~/.local/bin/local-llm status` and use `~/.local/bin/local-llm ask [--json]` or `http://127.0.0.1:8080/v1/chat/completions` (passing `ProxyHandler({})` or unsetting `http_proxy`/`https_proxy` in proxied shells).
<!-- <<< local-llm <<< -->
EOF
)

export RULE_BLOCK
for rule_file in "${HOME}/.gemini/GEMINI.md" "${HOME}/.copilot/copilot-instructions.md"; do
  RULE_TARGET="${rule_file}" "${VENV_PY}" - <<'PY'
import os, re
from pathlib import Path

p = Path(os.environ["RULE_TARGET"])
block = os.environ["RULE_BLOCK"].strip()
old = p.read_text(encoding="utf-8") if p.exists() else ""
pat = re.compile(r"<!-- >>> local-llm >>> -->.*?<!-- <<< local-llm <<< -->", re.S)
if pat.search(old):
    new = pat.sub(block, old)
else:
    sep = "\n\n" if old.strip() else ""
    new = (old.rstrip() + sep + block + "\n") if old.strip() else (block + "\n")
p.write_text(new, encoding="utf-8")
PY
done

echo "Installed CLI: ${CLI_PATH}"
echo "Installed Skills:"
echo "  - ${HOME}/.gemini/config/skills/local-llm/SKILL.md"
echo "  - ${HOME}/.cursor/skills/local-llm/SKILL.md"
echo "  - ${HOME}/.agents/skills/local-llm/SKILL.md"
echo "Updated Global Instructions:"
echo "  - ${HOME}/.gemini/GEMINI.md"
echo "  - ${HOME}/.copilot/copilot-instructions.md"

if [[ "${SKIP_LAUNCHD}" -eq 1 ]]; then
  echo "Skipped LaunchAgent installation (--skip-launchd)."
  exit 0
fi

mkdir -p "${AGENT_DIR}"
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY "${VENV_PY}" "${SERVE_PY}" print-launchd > "${PLIST_PATH}"
UID_NUM="$(id -u)"
launchctl bootout "gui/${UID_NUM}/com.benefuture.local-llm" >/dev/null 2>&1 || true
launchctl bootstrap "gui/${UID_NUM}" "${PLIST_PATH}"
echo "Installed & bootstrapped LaunchAgent: ${PLIST_PATH}"

for _ in $(seq 1 30); do
  if "${CLI_PATH}" status >/dev/null 2>&1; then
    echo "READY: shared Qwen3.6-35B-A3B-4bit server is up at http://127.0.0.1:8080/v1"
    "${CLI_PATH}" status
    exit 0
  fi
  sleep 2
done
echo "LaunchAgent bootstrapped; check status with: ${CLI_PATH} status"

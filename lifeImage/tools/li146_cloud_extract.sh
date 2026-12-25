#!/usr/bin/env bash
# LI.146 extractor on any Linux CPU (a Claude cloud session, a GitHub runner, a Linux machine): sets up a virtual environment once,
# builds the cleaned domain graph, and runs the extractor on the llama.cpp backend (Qwen3-4B Q4_K_M GGUF, downloaded on first use).
# Every argument goes to the extractor. Example, the first two tuning paragraphs scored against the Opus reference:
#   lifeImage/tools/li146_cloud_extract.sh --input data/library/li146/paragraphs_dev.jsonl --limit 2 --out preds/dev2.jsonl \
#     --eval-gold data/library/li146/dev10.opus_a.jsonl
# Paths are relative to lifeImage/. Set LI146_VENV to reuse another environment. The sealed test set is refused.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
venv="${LI146_VENV:-$here/.venv-extract}"
if [ ! -x "$venv/bin/python" ] || ! "$venv/bin/python" -c "import llama_cpp, sentence_transformers" 2>/dev/null; then
  python3 -m venv "$venv"
  "$venv/bin/pip" install -q --upgrade pip
  "$venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
  "$venv/bin/pip" install -q --prefer-binary -e "$here[cloud]" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
fi
cd "$here"
"$venv/bin/python" tools/li146_graph_hygiene.py --apply > /dev/null
exec "$venv/bin/python" -m lifeimage.li146_extractor --backend llamacpp "$@"

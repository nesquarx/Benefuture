#!/usr/bin/env bash
set -euo pipefail

# Host-only commands queued while running inside sandbox (no internet access in child shells).
# Run any queued commands below from your macOS Terminal when available.

# [2026-12-14] Replenish open_internet_pool.jsonl (+600 real internet items for 100-item milestone evals through 2k+)
cd /Users/arko.sen/Desktop/BfTest/wt-local-loop/lifeImage && python3 tools/fetch_open_eval_corpus.py --count 600

# [2026-12-21] LI.144 Task 2+3: Fetch and pin pageid+revid for 128 Wikipedia biographies (caches paragraphs with citation flags)
cd /Users/arko.sen/Desktop/BfTest/wt-local-loop/lifeImage && /Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python tools/fetch_li144_biographies.py

# [2026-12-21] LI.144: Fetch contemporary mundane biographies (bias_in_bios + LoC OFP + BLS Career Outlook)
cd /Users/arko.sen/Desktop/BfTest/wt-local-loop/lifeImage && /Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python tools/fetch_li144_mundane_biographies.py

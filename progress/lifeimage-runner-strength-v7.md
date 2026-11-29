# lifeimage-runner-strength-v7

Status: IN PROGRESS. Branch wip/runner-strength-v7 (worktree agent-a8b1e2c6a909e0967), dev branch merged at start.

## Steps
1. [x] pre-registration (lifeImage/data/gold/runner_strength_predictions.md)
2. [ ] strong answers fresh var0/var1 (+ filtered controls cal.s08, cal.s04)
3. [ ] validate; label_match strong batches; scorer
4. [ ] blind.v7 prompt + validator + red test; wave1 batches; ingest path
5. [ ] pytest green, merge, push, copy gitignored files to shared checkout

Resume: batches rebuilt with `python3 tools/build_two_pass.py pilot --blind-version 5 --sets controls,fresh` (in lifeImage/).

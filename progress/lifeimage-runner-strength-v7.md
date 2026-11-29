# lifeimage-runner-strength-v7

Status: DONE (pytest green 1864 passed); merged to dev branch.

## Steps
1. [x] pre-registration (lifeImage/data/gold/runner_strength_predictions.md), incl. the contamination caveat
2. [x] strong answers: blind.v5.fresh.var{0,1}.part0.strong.answers.jsonl, blind.v5.controls.var{0,1}.part0.strong.answers.jsonl (cal.s04, cal.s08 only; batch blind.v5.strongctl.var{0,1}.part0.jsonl); validated ok
3. [x] label_match.v1.strong_v5.part0-3 (192 tasks) via `build_two_pass.py label_match --strong`; scorer `build_two_pass.py report_strength` (lifeimage/runner_strength.py)
4. [x] blind.v7 prompt, validator (v7 = v6 additions with v5 enforced minimums), tests/test_blind_v7.py, 74 wave1 batch files (1,806 x 2 variants), ingest `tools/domain_refine.py --wave1`
5. [ ] full lifeImage pytest green, merge into claude/inspiring-cannon-uxvdxq, push, copy gitignored batches to shared checkout lifeImage/data/batches/

Resume: `cd lifeImage && python3 -m pytest -q`; rebuild batches with `python3 tools/build_two_pass.py pilot --blind-version 7 --sets wave1`.

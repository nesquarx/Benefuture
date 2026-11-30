Status: ACTIVE 2026-11-30 (worktree on wip/gaps-wave1, from 62b4825; no commits yet)

## Goal and acceptance
LI.77 first gap report for wave 1: `lifeImage/data/events/gaps_wave1.md` + `gaps_wave1.json` (tool `lifeImage/tools/gap_report.py`), by dimension (coarse fields, fine/leaf domains,
ATUS/HETUS and O*NET/ESCO coverage, life stages, regions, languages, harm types, magnitude and span bands, quantity coverage), a wave-2 plan (~2,500 statements, not generated),
field-pair sparsity and a life-level co-occurrence proposal. Pre-registration written before computing. No LLM batches.
Acceptance: `cd lifeImage && python3 -m pytest -q` green; merge into `claude/inspiring-cannon-uxvdxq` (fetch, merge FETCH_HEAD), push; WIP branch left if deletion refused.

## Decisions
- Wave-1 answers are read from `/home/user/Benefuture/lifeImage/data/batches/blind.v7.wave1.var0.part*.answers.jsonl` (gitignored).

## Done
(nothing yet)

## Next
Write pre-registration, then the tool, compute, write the report, tests, merge.

## Resume
`git checkout wip/gaps-wave1`; `python3 lifeImage/tools/gap_report.py` (once written).

Status: DONE (pending lead review) 2026-12-04; branch `wip/li5b-subdomains` (from `origin/wip/li5c-depth` e91600c); no LLM batch run, no runner

## Goal and acceptance
LI.86 (scale up subdomains), LI.54 (every coarse field has fine domains, harm included), LI.71-72 (polyhierarchy, strongest-tie parent, phrasal names). Deterministic tooling plus runner-ready batches only.
Acceptance: predictions first (`lifeImage/data/fine/expansion_v1_predictions.md`); `lifeimage/fine/expand.py` + `tools/fine_expand.py`; outputs `expansion_v1.json`, `expansion_v1.md`, batches of 25 tasks
(`prompts/fine_expand.v1.md`: accept, rename, reparent, reject) with an ingest to `fine_v2_expanded_draft.jsonl` and an extended migration (new ids only); inputs copied to `data/answers/fine_expand_v1/inputs/`;
`data/events/loop_targets_v1.json` in the format `generation_loop` reads; acceptance and counterexample tests; `cd lifeImage && python3 -m pytest -q` green.

## Decisions
- Thin = fewer than 3 fine children by placement (heaviest upstream link, LI.72), or wave-1 event-thin with fewer than 5. Governed `fineexpand.*` (11 keys, `governed.py`, listed in `lifeImage/README.md`).
- Four sources: O*NET DWAs, refinement leaf candidates, wave-1 gap rows, and (added, reported apart) the sub-kinds a thin field's description enumerates. Candidates only for thin placement: strongest-tie parent must be thin, else `placed_elsewhere`.
- Task-step rule for DWAs: after the leading verb, generic nouns and task modifiers are dropped; none left = `step.no_content`; a paperwork or communication verb needs two words left = `step.communication_verb`.
- Dedupe: stemmed label Jaccard at least 0.8 against v2 labels, aliases and coarse labels; merge across sources; fill each field to 6 children (design change after the first run: a fixed cap of 6 lifted fields past the median; recorded in `expansion_v1.md`).
- Probes mixed into the batches (roles in the manifest only): 16 DWAs rejected as task steps and 20 duplicates dropped; an `accept` there is a false rejection (`expansion_v1_ingest.json`).
- Loop targets: `generation_loop.load_targets` and `tools/generation_loop.py batches --targets FILE` added; the targets hold thin coarse fields, unreached v2 fine domains under a thin field, and all pending candidates.
- `fine_expand` answers may carry `name` (schema, `RUNNER.md`, `validate.py` hook for `rename`).
- Not done: COORDINATION.md claim (coordination notes go to main, which this task may not push to); lead to register.

## Done
- Predictions written and pushed before the code ran. Result in `data/fine/expansion_v1.md`: 8 in range, 2 near, 4 miss of 14 (see the file for the lessons: first-link versus placement counts, permissive step rule, gap rows add almost nothing, descriptions are the largest source).
- 85 thin fields (66 under k, 19 event-thin), 13 harm fields, all reached by at least one candidate; 318 candidates (descriptions 217, refinement 86, O*NET 34, gaps 2; some have two sources), 15 batches.
- Tests: `tests/test_fine_expand.py` (44); full suite `cd lifeImage && python3 -m pytest -q`: 2061 passed (baseline 2017); `tests/test_responsibility.py` unitless prefixes gained `fineexpand.`.

## In progress
none

## Next
Lead: run the 15 `fine_expand.v1` batches on Haiku runners (`data/batches/`, gitignored; regenerate with `python3 lifeImage/tools/fine_expand.py run`), then `ingest`; round-1 generation on `loop_targets_v1.json`.

## Files touched
`lifeimage/fine/expand.py`, `tools/fine_expand.py`, `prompts/fine_expand.v1.md`, `tests/test_fine_expand.py`, `lifeimage/governed.py`, `lifeimage/validate.py`, `lifeimage/generation_loop.py`, `tools/generation_loop.py`, `schemas/answer.schema.json`,
`prompts/RUNNER.md`, `README.md`, `data/fine/README.md`, `data/fine/expansion_v1*`, `data/events/loop_targets_v1.json`, `data/answers/fine_expand_v1/inputs/`.

## Resume
`cd lifeImage && python3 tools/fine_expand.py run && python3 -m pytest -q tests/test_fine_expand.py`; after answers: `python3 tools/fine_expand.py ingest --answers-dir <dir>`.

Status: DONE 2026-11-28 (merged into claude/inspiring-cannon-uxvdxq; full suite 1840 passed, 7 skipped, 1 xfailed; no LLM batch run)

## Goal and acceptance
Task A: `blind.v6` (v1-v5 kept), changing only: (1) content = what the event engages, exchanges or consumes; (2) competence `basis_hint` {shown, implied} per label and
`competence_basis(mode, validation, hint)`; (3) minimum list lengths become guidance (validator no longer rejects short lists; report measures them); (4) per-event
`quantities` {timespan, costs, counts} (LI.76), `counts.world` null. Red tests first. Batches built over 32 controls + 8 profile + 3 fresh items x 2 variants, not run.
Pre-registration `lifeImage/data/gold/blind_v6_predictions.md` (confidence 0.5).
Task B: `lifeimage/domain_refine.py` + `tools/domain_refine.py`: from validated blind answers (version >= 5) label frequency per facet, label co-occurrence within events
(`data/refinement/label_cooccurrence_v1.json`), synonym candidates (exact/normalised against domain labels and aliases), leaf candidates (min count governed, parent =
strongest co-occurring existing domain, world frequency); written to the refinement log with sources `blind_frequency`, `leaf_candidate`, never into memberships.
Acceptance: `cd lifeImage && python3 -m pytest -q` green; merge into `claude/inspiring-cannon-uxvdxq` (fetch, merge FETCH_HEAD), push, delete `wip/blind-v6`.

## Decisions
- Worktree started from bd3a158; `wip/blind-v6` created from the fetched dev branch head dc1f659.
- v5 answers (gitignored) live in the shared checkout `/home/user/Benefuture/lifeImage/data/batches/blind.v5.*`; read-only for the smoke test.

## Done
- Task B built: `lifeimage/domain_refine.py`, `tools/domain_refine.py`, `refinement.py` (sources, `log_aggregates`, summarise skips blind_frequency), `data/refinement/README.md`; smoke on v5 answers
  (43 items, 107 events, 1444 labels, 56 synonym candidates, 92 leaf candidates all with parent, 602 domain pairs, 2428 label pairs) written into `data/refinement/`.
- BACKPROPAGATION Built lines (LI.75, LI.76).
- Red tests: `lifeImage/tests/test_blind_v6.py`, `lifeImage/tests/test_domain_refine.py`.
- Task A built and green (231 tests across blind v4-v6): `validate.py` (version 6: basis_hint, quantities, no minimums), `two_pass.py` (competence_basis hint, states_quantity, blind_v6_report, LATEST 6),
  `governed.py` (4 values) + README, `prompts/blind.v6.md` (generated from v5 by a scratch script; the file is the source now), `data/gold/blind_v6_predictions.md`, `tools/build_two_pass.py`.
- v6 batches built (gitignored): `lifeImage/data/batches/blind.v6.{controls,fresh}.var{0,1}.part0.jsonl` (40 and 3 tasks).

## In progress
(nothing)

## Next
Run `blind.v6` batches (runners), then `build_two_pass.py label_match --blind-version 6`, run them, `report_v6`. Rebuild batches: `python3 tools/build_two_pass.py pilot --blind-version 6 --sets controls,fresh`.
Re-run the feed on new answers: `python3 tools/domain_refine.py --blind-version 5[,6]`.

## Files touched
lifeImage/{prompts/blind.v6.md,lifeimage/{validate,two_pass,governed,refinement,domain_refine}.py,tools/{build_two_pass,domain_refine}.py,tests/{test_blind_v6,test_domain_refine,test_blind_v5,test_responsibility}.py,
README.md,BACKPROPAGATION.md,data/gold/blind_v6_predictions.md,data/refinement/*}; progress/lifeimage-blind-v6.md

## Resume
cd /home/user/Benefuture/.claude/worktrees/agent-ade322f177262db7e/lifeImage && python3 -m pytest -q tests/test_blind_v6.py tests/test_domain_refine.py

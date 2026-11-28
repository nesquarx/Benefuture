Status: IN PROGRESS (started 2026-11-28)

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
- Red tests written: `lifeImage/tests/test_blind_v6.py` (baselines pass on v5 code, v6 tests red), `lifeImage/tests/test_domain_refine.py` (157 red, 6 baseline pass).

## In progress
Implement validator (`blind.v6`), `competence_basis` hint, report, governed values, prompt, then domain_refine.

## Next
tests -> validator/two_pass/governed -> prompt -> predictions -> batches -> domain_refine -> README/BACKPROPAGATION notes -> merge.

## Files touched
(none yet)

## Resume
cd /home/user/Benefuture/.claude/worktrees/agent-ade322f177262db7e/lifeImage && python3 -m pytest -q tests/test_blind_v6.py tests/test_domain_refine.py

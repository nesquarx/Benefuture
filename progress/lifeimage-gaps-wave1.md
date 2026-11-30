Status: ACTIVE 2026-11-30 (wip/gaps-wave1; waiting on the full pytest run, then merge)

## Goal and acceptance
LI.77 first gap report for wave 1: `lifeImage/data/events/gaps_wave1.md` + `gaps_wave1.json` (tool `lifeImage/tools/gap_report.py`, library `lifeimage/gaps.py`), by dimension, a wave-2 plan (~2,500
statements, not generated), field-pair sparsity and a life-level co-occurrence proposal with sizing. Pre-registered first. No LLM batches.
Acceptance: `cd lifeImage && python3 -m pytest -q` green; merge into `claude/inspiring-cannon-uxvdxq` (fetch, merge FETCH_HEAD), push; WIP branch left if deletion refused.

## Decisions
- Answers read from `/home/user/Benefuture/lifeImage/data/batches` (gitignored; pass `--answers-dir`).
- Reached = a blind label equals a domain label or alias (no pass-2 mapping on wave 1); fine domains reach a field through placement parents (upstream, else overlap). Gives 221 reached (lead: 222).
- Verdicts: ATUS >= 50% not met (15.1%), O*NET < 30% met (0 of 9, pool tiny), harm types all reached.

## Done
Pre-registration, `gaps.py`, `gap_report.py`, `tests/test_gaps.py` (27 pass), report md/json, reading section, BACKPROPAGATION LI.77 Built line, WAVES.md pointer.

## Next
Full pytest, merge, push, report to lead.

## Resume
`git checkout wip/gaps-wave1`; `python3 lifeImage/tools/gap_report.py --answers-dir /home/user/Benefuture/lifeImage/data/batches` (about 100 s; `--no-eventgen` drops the sizing, do not commit that).

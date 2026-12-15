Status: DONE (pending lead review) 2026-12-04; branch `wip/li5a-fine-audit` (from dev head d1326eb); no LLM batch run

## Goal and acceptance
LI.84 (author): audit and prune irrelevant, historical, fictional or oddly placed fine domains, fix misplacements (the 99 unparented overlap-fallback domains), make granularity and naming homogeneous.
Deterministic only (no model, no runners). Acceptance: predictions first (`lifeImage/data/fine/audit_v1_predictions.md`); `lifeimage/fine/audit.py` rules with rule id and evidence; outputs
`audit_v1.json`, `audit_v1.md`, `fine_v2_draft.jsonl`, `fine_v1_to_v2_migration.json`; borderline `fine_audit.v1` batches (25 tasks) with prompt and ingest; dual-suite tests; `cd lifeImage && python3 -m pytest -q` green.

## Decisions
- v0 untouched; ids unchanged (they are order-free slugs by design, so word-order differences in ids are not renamed); naming is proposed as `label` in the draft (sentence case, abbreviations spelled out), old label kept as an alias when it differs by more than case.
- Keyword rules apply only to noisy sources (Wikidata, LCSH, EuroVoc, Getty, disease ontologies) and the "class seen in public records" template; ATUS, ESCO, O*NET, BLS and OpenAlex words ("interior decoration") are never flagged.
- Life-event support = max of label co-occurrence, synonym and blind-synonym counts in `data/refinement/` (only 393 of 1,634 fine domains have any); a supported domain (at least 5) is review, never prune.
- Parent evidence (name + sibling overlap + co-occurrence) is thresholded on a hold-out of the parented domains with placement hidden (precision 0.845, coverage 0.19 at 0.5/0.2): conservative, so most of the 99 go to runners.
- Prune questions hide the rule evidence from the runner (no anchoring); a 15% check sample of mechanical outcomes and a 50-domain recall probe (rule-clean, Wikidata-only, no support) are mixed into the same batches, roles only in the manifest.
- Governed thresholds: nine `fineaudit.*` values in `lifeimage/governed.py` and `lifeImage/README.md`.

## Done
- Predictions (commit 6e33965), audit module (`lifeimage/fine/audit.py`, `audit_draft.py`, `audit_tasks.py`), tool `tools/fine_audit.py` (`run`, `ingest`), prompt `prompts/fine_audit.v1.md`, RUNNER.md line, outputs, 14 batches (330 tasks), `tests/test_fine_audit.py` (27 tests).
- Result against predictions: `lifeImage/data/fine/audit_v1.md` (7 in range, 3 near, 5 miss of 15; the class flags and mechanical resolution fell short because the pool holds few historical or fictional domains and name evidence alone places few).

## In progress
(nothing)

## Next
Local agent dispatches the 14 batches in `lifeImage/data/answers/fine_audit_v1/inputs/` to Haiku runners (copy to `lifeImage/data/batches/` first), then `python3 lifeImage/tools/fine_audit.py ingest` and review `audit_v1_ingest.json` (check agreement, probe prune rate) before any adoption of `fine_v2_reviewed.jsonl`.

## Files touched
`lifeImage/lifeimage/fine/audit*.py`, `lifeImage/tools/fine_audit.py`, `lifeImage/prompts/fine_audit.v1.md`, `lifeImage/prompts/RUNNER.md`, `lifeImage/lifeimage/governed.py`, `lifeImage/README.md`, `lifeImage/data/fine/{README.md,audit_v1*,fine_v2_draft.jsonl,fine_v1_to_v2_migration.json}`, `lifeImage/data/answers/fine_audit_v1/inputs/`, `lifeImage/tests/test_fine_audit.py`.

## Resume
`git checkout wip/li5a-fine-audit; python3 lifeImage/tools/fine_audit.py run` (regenerates all outputs, deterministic); `cd lifeImage && python3 -m pytest -q tests/test_fine_audit.py`.

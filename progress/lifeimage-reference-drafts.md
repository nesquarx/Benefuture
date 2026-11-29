Status: IN PROGRESS (branch wip/reference-drafts)

## Goal and acceptance
Draft reference categorisations (author's LI.71-LI.75 style) for 30 held-out events from `lifeImage/data/events/catalogue_v1_heldout.jsonl`, plus LI.76
quantities, for the author to correct. Deliverables: `lifeImage/data/gold/reference_drafts_v1.md` (correction sheet), `reference_drafts_v1.jsonl` (status draft),
`lifeImage/tools/reference_sheet.py` (sheet -> `reference_v1.jsonl`, status author) with a round-trip test, and a guard test that no statement or multi-word
label of the 30 appears in `lifeImage/prompts/*.md`. No LLM batch, no prompt edits. Acceptance: `cd lifeImage && python3 -m pytest -q` green; merge into
`claude/inspiring-cannon-uxvdxq`.

## Done
- Branch created from dev head 3539112.

## Next
Select 30, write drafts JSONL, renderer/parser, tests.

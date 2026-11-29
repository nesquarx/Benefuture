Status: DONE 2026-11-29 (merged into claude/inspiring-cannon-uxvdxq; lifeImage suite 1852 passed, 7 skipped, 1 xfailed; no LLM batch, no prompt edits)

## Goal and acceptance
Draft reference categorisations (author's LI.71-LI.75 style) for 30 held-out events from `lifeImage/data/events/catalogue_v1_heldout.jsonl`, plus LI.76
quantities, for the author to correct. Deliverables: `lifeImage/data/gold/reference_drafts_v1.md` (correction sheet), `reference_drafts_v1.jsonl` (status draft),
`lifeImage/tools/reference_sheet.py` (sheet -> `reference_v1.jsonl`, status author) with a round-trip test, and a guard test that no statement or multi-word
label of the 30 appears in `lifeImage/prompts/*.md`.

## Done
- 30 items, 38 events (8 compound statements split). The sheet is the source; regenerate the drafts JSONL with
  `python3 tools/reference_sheet.py parse --out data/gold/reference_drafts_v1.jsonl --status draft`.
- The guard caught 6 labels shared with prompts (an invented exam example in blind.v5/v6, food preparation in map.v1/v2, higher and adult education); they were rephrased.

## Next
Author corrects the sheet; then `cd lifeImage && python3 tools/reference_sheet.py parse` writes `data/gold/reference_v1.jsonl` (the guard covers it too).

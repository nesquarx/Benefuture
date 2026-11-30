Status: ACTIVE 2026-11-30 (wip/label-map; red tests first)

## Goal and acceptance
Map wave 1's blind labels onto domains (LI.67/68/71/76/77): label set (>= `labelmap.min_count` items, not exactly matched), deterministic TF-IDF shortlist (top 10 + parent) with recall
on the known exact synonyms >= 0.85, task `label_map.v1` batches (main 25 tasks each, a 10% check sample as a separate second-variant set), ingest into the synonym log, the refinement
log and a per-event domain membership view, pre-registered predictions. No LLM batches run here.
Acceptance: `cd lifeImage && python3 -m pytest -q` green; merge into `claude/inspiring-cannon-uxvdxq` (fetch, merge FETCH_HEAD), push; WIP branch left if deletion refused.

## Decisions
- Answers read from `/home/user/Benefuture/lifeImage/data/batches` (gitignored). Built batch files are copied there at the end.
- Label key is (facet, normalised label); items are counted within the facet; the gloss is the modal one.

## Done
(nothing yet)

## Next
Red tests (`tests/test_label_map.py`), then `lifeimage/label_map.py`, prompt, tool, predictions file.

## Resume
`git checkout wip/label-map`; read this file and `git log -3`.

Status: DONE 2026-11-30 (wip/label-map merged into claude/inspiring-cannon-uxvdxq; batches built, not run)

## Goal and acceptance
Map wave 1's blind labels onto domains (LI.67/68/71/76/77): label set (>= `labelmap.min_count` items, not exactly matched), deterministic TF-IDF shortlist (top 10 + parents) with recall
on the known exact synonyms, task `label_map.v1` batches (main 25 tasks each, a 10% check sample as a separate second-variant set), ingest into the synonym log, the refinement
log and a per-event domain membership view, pre-registered predictions. No LLM batches run here.
Acceptance met: `cd lifeImage && python3 -m pytest -q` green (1932 passed); merged into `claude/inspiring-cannon-uxvdxq`.

## Decisions
- Answers read from `/home/user/Benefuture/lifeImage/data/batches` (gitignored). Built batch files copied there.
- Label key is (facet, normalised label); items counted within the facet; the gloss is the modal one; examples are two event texts of distinct statements drawn by hash.
- Shortlist recall on the 399 known matches with the matching text hidden: top 10 holds the domain for 0.65 (field-level 0.77), below 0.85, so up to 5 placement parents of the top candidates are added
  as parent-level candidates: domain or ancestor on the shortlist 0.92. Parent text (weight 1.5) raised the top-10 share from 0.47 to 0.66; character n-grams did not help.
- 21 labels share no word with any domain: no task (a task needs a shortlist id), read as none, listed in `label_map_prepare_v1.json`.
- Coverage baseline reproduces the gap report (221 fields, 2.0% pairs at support 2+); that pair measure also counts sector ids that fine domains placed under a sector bring, `fields_only` reports the 247-field count.
- Ingest mechanics checked on synthetic answers in a scratch directory (not results, not committed).

## Next
Runners answer `label_map.v1.wave1.part*.jsonl` (204) and `label_map.v1.wave1.check.part*.jsonl` (21), then `python3 lifeImage/tools/label_map.py ingest`; judge the three predictions.

## Resume
`git checkout wip/label-map`; `python3 lifeImage/tools/label_map.py prepare --answers-dir /home/user/Benefuture/lifeImage/data/batches --out lifeImage/data/batches` rebuilds the batches.

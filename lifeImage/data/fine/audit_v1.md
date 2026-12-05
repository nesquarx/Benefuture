# Fine audit v1: result (LI.84, task LI5a)

Rules: `lifeimage/fine/audit.py`; predictions written first in `audit_v1_predictions.md`; tool `tools/fine_audit.py run`. v0 (`fine_v0.jsonl`, 1,634 domains) is unchanged; the draft is `fine_v2_draft.jsonl` with `fine_v1_to_v2_migration.json`.

## Predictions against measurements

| Quantity | Predicted (range) | Measured | Verdict |
|---|---|---|---|
| flagged historical | 35 (15 to 80) | 3 | miss |
| flagged fictional or mythical | 30 (10 to 70) | 3 | miss |
| flagged honorific, title or award | 45 (25 to 80) | 21 | near (within x1.5) |
| flagged meta (template, Wikimedia, abstract classes) | 40 (20 to 90) | 19 | near (within x1.5) |
| distinct domains with a class flag | 150 (90 to 260) | 51 | miss |
| of these, prune severity (no event support) | 120 (70 to 220) | 34 | miss |
| domains with no event support | 1200 (1000 to 1400) | 919 | near (within x1.5) |
| unparented (overlap-only) domains | 99 (99 to 99) | 99 | in range |
| unparented resolved mechanically | 40 (20 to 70) | 7 | miss |
| unparented needing review | 59 (29 to 79) | 91 | near (within x1.5) |
| naming deviations from sentence case | 1080 (900 to 1300) | 1,110 | in range |
| structural naming deviations | 130 (60 to 250) | 192 | in range |
| near-duplicate fine pairs | 40 (15 to 100) | 17 | in range |
| granularity outlier parents (high or single child) | 45 (20 to 90) | 35 | in range |
| fine domains under a sector only | 90 (40 to 160) | 117 | in range |

Tally: 6 in range, 4 near, 5 miss, of 15.

Lessons from the misses: flagged historical (3 against 35); flagged fictional or mythical (3 against 30); distinct domains with a class flag (51 against 150); of these, prune severity (no event support) (34 against 120); unparented resolved mechanically (7 against 40). The data held far fewer historical, fictional and title domains than expected: the pool's Wikidata classes are mostly modern concepts, and the noise is of other kinds (record classes such as awards and works, science objects, weakly placed concepts), which the rules catch only in part. The recall probe in the batches measures what they miss.

## What the draft does

- Verdicts over the 1,634 v0 domains: keep 1368, merge 3, prune 34, review 229 (`merge` is a mechanical identical-name merge; `review` goes to the runners).
- Migration rows: keep 1597, merged_into 3, pruned 34; 229 of the kept domains await a runner verdict. The draft holds 1,597 domains.
- Parents: 99 unparented, of which 7 resolved mechanically and 1 pruned by a class rule; 117 under a sector only, of which 15 resolved. Hold-out of the same evidence on the parented domains with the placement hidden: precision 0.8453 at coverage 0.1869 (265 of 1418 resolved, 224 correct), at the governed thresholds.
- Granularity: 6.0 median fine children per coarse field (Q1 3.0, Q3 9.0, fence 18.0); 14 crowded fields, 21 with one child. Per-sector means in `audit_v1.json` (`granularity.sectors`).
- Duplicates: 17 near-duplicate fine pairs (3 identical word sets, merged), 3 fine domains restating a coarse field; 53 coarse duplicate candidates (the weak-association scrutiny list) as merge proposals, none applied.
- Naming: 1,110 labels not in sentence case (proposed `label` in the draft; the v0 label stays as an alias when it differs by more than case), 192 with a structural deviation (comma inversion, parenthetical, abbreviation, over 6 words) recorded in `audit_v1.json` (`naming`) and not rewritten. Ids are unchanged (they are order-free slugs by design).

## Batches

330 tasks in 14 batches (`fine_audit.v1.part<n>.jsonl`, 25 tasks each, prompt `prompts/fine_audit.v1.md`): borderline/merge 17, borderline/merge_coarse 53, borderline/prune 17, borderline/reparent 184, check/merge 1, check/prune 5, check/reparent 3, probe/prune 50. The check sample (`check`) and the recall probe (`probe`) are mixed into the same batches; `data/answers/fine_audit_v1/inputs/fine_audit.v1.manifest.json` records each task's role for `ingest`.

## Governed thresholds added (`lifeimage/governed.py`)

- `fineaudit.check_share` = 0.15
- `fineaudit.dup_jaccard` = 0.8
- `fineaudit.mapped_min_weight` = 0.1
- `fineaudit.max_label_words` = 6
- `fineaudit.outlier_iqr` = 1.5
- `fineaudit.reparent_cooc_share` = 0.6
- `fineaudit.reparent_margin` = 0.2
- `fineaudit.reparent_min_cooc` = 3
- `fineaudit.reparent_min_name` = 0.5
- `fineaudit.support_protect` = 5

## Class flags by rule

- `cls.fictional.fiction`: 1
- `cls.fictional.lore`: 2
- `cls.historical.ancient`: 1
- `cls.historical.ancient_place`: 1
- `cls.historical.defunct`: 1
- `cls.honorific.fellowship`: 1
- `cls.honorific.template_award`: 20
- `cls.irrelevant.science_object`: 5
- `cls.meta.linguistic`: 2
- `cls.meta.template_education`: 1
- `cls.meta.template_employer`: 1
- `cls.meta.template_membership`: 4
- `cls.meta.template_work`: 11
- `dup.near_name`: 34
- `dup.restates_coarse`: 3
- `parent.sector_only`: 117
- `parent.unparented`: 99

Review of the keyword rules by a hand sample is the job of the check sample and the probe; `cls.fictional.fiction` caught `f.witchcraft` (a belief, arguably real), which is the kind of error the runner is there to catch.


## Re-run on mapped support

Task LI6 (2026-12-05), after the `label_map.v1` wave-1 ingest. The audit had never gone to runners; support now also counts the events whose blind labels the label map placed on a fine domain
(`data/refinement/label_map_events_v1.jsonl`, events with the domain at weight above `fineaudit.mapped_min_weight` = 0.1; the support is still the maximum over the logs, so it never falls). The audit reads the 1,634
v0 domains, so the 164 domains `fine_expand.v1` accepted (the 1,761-domain `fine_v2_expanded_draft.jsonl`) are outside it; they were judged by their own runners. Outputs, draft, migration and the 14 batches (also
under `data/answers/fine_audit_v1/inputs/`) were regenerated. Rules, thresholds other than the new one, and the hold-out calibration (precision 0.845 at coverage 0.187) are unchanged.

| Count | Before (committed run) | Re-run on mapped support |
|---|---|---|
| Domains with no support | 1,241 (1,130 once the label-map synonyms entered the synonym log alone) | 919 |
| Prune verdicts (all class flags with support under 5) | 34 | 34 |
| Review verdicts / pending runner verdicts | 229 / 229 | 229 / 229 |
| Unparented domains resolved mechanically (of 99) | 7 | 7 |
| Unparented needing review | 91 | 91 |
| Draft domains / migration (keep, pruned, merged) | 1,597 / 1,597, 34, 3 | 1,597 / 1,597, 34, 3 |
| Batches (tasks) | 14 (330) | 14 (330) |

Reading: mapped support changes what has support (322 more domains, 25%), not what the rules decide. The keyword prunes were already domains no event reaches, parent resolution reads the co-occurrence
pairs, which the label map does not feed here, and the reviewed-list rules do not read support. Only the 50 recall probes (drawn from support-free domains) change their members. Of the 34 prune-flagged
domains, two gain mapped support of 3 or more (`f.concept_mathematical` at any positive weight, `f.medal` at both), none reaches the protect bar of 5, so all 34 stay prune proposals for the runners'
check sample (LOOP.md item 8).

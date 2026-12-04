# Fine expansion v1: result (LI.86, LI.54, task LI5b)

Rules: `lifeimage/fine/expand.py`; predictions written first in `expansion_v1_predictions.md`; tool `tools/fine_expand.py run`. The v2 draft (`fine_v2_draft.jsonl`) is unchanged; accepted candidates enter `fine_v2_expanded_draft.jsonl` only through `tools/fine_expand.py ingest`.

## Predictions against measurements

| Quantity | Predicted (range) | Measured | Verdict |
|---|---|---|---|
| coarse fields with zero fine children | 6 (6 to 6) | 2 | miss |
| coarse fields under k = 3 children | 70 (70 to 70) | 66 | near (within x1.5) |
| thin fields (under k, or event-thin with under 5 children) | 95 (80 to 115) | 85 | in range |
| harm fields that are thin | 15 (8 to 25) | 13 | in range |
| DWAs rejected as pure task steps | 940 (626 to 1,357) | 425 | near (within x1.5) |
| raw candidates before dedupe | 450 (250 to 800) | 754 | in range |
| near-duplicate rate against the v2 draft | 12% (5% to 25%) | 12% | in range |
| candidates proposed | 320 (180 to 550) | 318 | in range |
| share with a refinement source | 40% (25% to 55%) | 27% | in range |
| share with a description source | 30% (15% to 45%) | 68% | miss |
| share with an O*NET source | 15% (5% to 30%) | 10% | in range |
| share with a gap-row source | 12% (4% to 25%) | 1% | miss |
| zero-child fields with at least one candidate | 5 (4 to 6) | 2 | miss |
| runner batches (25 tasks each) | 13 (8 to 22) | 15 | in range |

Tally: 8 in range, 2 near, 4 miss, of 14.

Misses: coarse fields with zero fine children (measured 2 against 6); share with a description source (measured 68% against 30%); share with a gap-row source (measured 1% against 12%); zero-child fields with at least one candidate (measured 2 against 5).

Lessons:

- The two exact predictions (6 fields with no child, 70 under k) were read from the first upstream link as written in the file; the tool counts children by placement, the heaviest upstream link (LI.72), which moves a few fields (2 with no child, 66 under k). The prediction file keeps its numbers; the counting rule is the tool's.
- The task-step rule is permissive: after the leading verb and the generic nouns, most work activities still hold a word ('Analyze financial information' keeps 'financial'), so 20% are rejected, not 45%. Precision of what passes is the runners' question, not the rule's; the probe measures the rule's false rejections only.
- The gap rows reach almost nothing: the ATUS and ESCO rows that wave 1 did not match are mostly already domains of the v2 draft (the pool was built from the same lists), and the rest tie to fields that are not thin. Their share of the proposed list is about 1%, against 12% predicted; O*NET reaches the work fields as predicted and little of the life fields.
- The field descriptions are the largest source (two thirds of the candidates), which the prediction underrated; they guarantee every thin field a candidate, so no field needed an explicit reason, but their items are single words more often than the other sources (flag `single_word`) and the runners will rename or reject many.
- Design change after the first run (recorded, the verdicts above are against the original prediction): a field was first capped at 6 candidates, which lifted thin fields to 7 to 9 children, past the median. The cap is now the fill to `fineexpand.target_children` (6) minus the field's children, at least one, which matches the stated aim of lifting to the median and not past it.

## Candidates by source

| Source | rows | no field | placed under a populated field | raw (thin placement) | duplicate of v2 | proposed (incl. merged) |
|---|---|---|---|---|---|---|
| refinement | 1,410 | 0 | 1,115 | 295 | 5 | 87 |
| description | 258 | 0 | 0 | 258 | 22 | 217 |
| onet | 1,662 | 1,226 | 300 | 136 | 0 | 32 |
| gaps | 515 | 94 | 356 | 65 | 60 | 2 |

318 candidates in 85 fields (20 with more than one source, 320 more cut by the fill of each field to 6 children). Sources named by the task: refinement 87, O*NET 32, gap rows 2; the fourth, field descriptions, adds 217 (a candidate with two sources counts under each).

## Thin fields

85 thin fields (66 under k = 3, 19 more event-thin with under 5 children): 85 get at least one candidate; of the 2 with no fine child, 2 do. Harm fields: 13 thin, 13 with a candidate, 0 with an explicit reason and no candidate.

Thin fields with no candidate (0), each with its reason:


If every candidate were accepted, thin fields would reach: 4 children: 10, 5 children: 8, 6 children: 67. Ingest decides what is accepted.

## Task-step rule

425 of 2,087 O*NET work activities (20%) name a task step and not a domain of activity: `step.communication_verb` 134, `step.no_content` 291. The probe in the batches puts 16 of them to the runners (those with a field to name); an `accept` measures a false rejection.

## Duplicates

87 of 754 raw candidates (12%) match an existing domain at Jaccard 0.8 or more; 20 of them are put to the runners as a probe.

## Batches

354 tasks in 15 batches (`fine_expand.v1.part<n>.jsonl`, 25 tasks each, prompt `prompts/fine_expand.v1.md`): main 318, probe_dup 20, probe_step 16. Roles live in `data/answers/fine_expand_v1/inputs/fine_expand.v1.manifest.json`.

## Generation loop targets

`data/events/loop_targets_v1.json`: 85 thin coarse fields, 447 fine domains (318 pending candidates, the rest existing v2 domains under a thin field that no wave-1 event reached); read by `tools/generation_loop.py batches --targets`.

## Governed thresholds added (`lifeimage/governed.py`)

- `fineexpand.batch_tasks` = 25
- `fineexpand.dup_jaccard` = 0.8
- `fineexpand.gap_k` = 5
- `fineexpand.leaf_min_items` = 2
- `fineexpand.leaf_min_parent_score` = 0.4
- `fineexpand.min_content_words` = 1
- `fineexpand.min_tie` = 0.5
- `fineexpand.near_jaccard` = 0.5
- `fineexpand.probe_size` = 20
- `fineexpand.target_children` = 6
- `fineexpand.thin_k` = 3

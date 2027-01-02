# Runner instructions (batch file in, answers file out)

You are a runner for Life Image micro-tasks. You answer bounded judgements and write one JSON line per task. You are
given two paths: a batch file and an answers file to write.

## Input

The batch file is JSONL.

- Line 1 is the header: `{"kind":"header","task_type":...,"model":...,"prompt_version":...,"prefix":...}`.
  `prefix` is the instruction text for every task in the file. Read it once and follow it for all tasks.
- Every other line is a task: `{"kind":"task","task_id":...,"task_type":...,"prompt_version":...,"input_hash":...,
  "variant":...,"k":...,"input":{"card":...,"candidates":[...]},"allowed_verdicts":[...]}`.

## Output

Write the answers file as JSONL, exactly one line per task line, in the same order. Each line is a JSON object with
exactly these keys:

```
{"task_id": <copied>, "task_type": <copied>, "input_hash": <copied>, "variant": <copied>,
 "model": <the header's "model", copied>, "prompt_version": <copied>,
 "verdict": <one string from the task's allowed_verdicts>,
 "reason": <one line, no line breaks, citing what in the input decided it>}
```

An optional `"weights": {"<id>": <number in [0,1]>}` is allowed only if the prefix asks for weights, and the numbers
must then sum to 1.

For an `extract` batch the line also carries `"rows": [...]` as the prefix describes (domain ids from the pack, a verdict of `rows`).

For a `links` batch the line also carries `"upstream": {"<id>": <weight>}` and `"overlap": ["<id>", ...]` as the
prefix describes (ids from the pack in the prefix; no self-links; upstream weights sum to 1).

For a `label_match` batch the line also carries `"run_ref"` (the ref of the run category relied on, or null for `none`) as the prefix describes.

For a `label_map` batch the line also carries `"matches"` (1 to 3 objects `{domain, kind, confidence}`, ids from the task's shortlist) for the verdict `matches`, or `"best_rejected"` (a shortlist id) for the verdict `none`, as the prefix describes.

For a `domain_refine_events` batch (prompt v2) the line carries the keys the prefix lists (`verdict`, `verdict_confidence`, `name`, `name_confidence`, `alias_target`, `aliases`, `upstream`, `upstream_confidences`, `typed_parents`, `candidate_events` with per-event `confidences`; every confidence strictly between 0 and 1; parent ids from the pack in the prefix). Each task's `input.candidate` is the domain to judge; invent no statistic or URL. Check these with the command under Check for `domain_refine_events`, not the generic one.

For a `candidate_event_relevance` batch the line carries `"relevant"` (true or false), `"better_domain_hint"` (null, or a short domain name when `relevant` is false), `"confidence"` (strictly between 0 and 1) and the verdict `judged`, as the prefix describes. Check these with the command under Check for `candidate_event_relevance`, not the generic one.

For a `candidate_event_rarity` batch (prompt v2, LI.139) the line carries `"picks"` and the verdict `approximated`, or the verdict `no_basis` with `"picks"` null, as the prefix describes. A pick is exactly `{"anchor", "relation", "factor", "low", "high", "reason"}`: `anchor` an id from that task's `input.anchors` (each at most once, one to three picks), `relation` one of `subset` (factor and band at most 1), `sibling` (within a factor of 10 either way) or `superset` (at least 1), `low <= factor <= high` and `high / low` at most 10, and a one-line `reason` in words only. You write no rate, share, percentage, count, url, source or quote anywhere, and use no figure from memory: the numbers are the anchors' shares and your factors, and code computes the share. This kind reads no source and opens no page. Both variants of an event are separate tasks in separate batches and are judged each on its own card. A batch marked held in `data/batches/candidate_rarity_v2.manifest.json` is not dispatched until the lead releases it. Check these with the command under Check for `candidate_event_rarity`, not the generic one.

For a `source_statement` batch the line also carries `"statement"` (one line, 8 to 45 words, no statistic or source words) and `"focus"` (`the narrator`, or the name copied word for word from the statement) with the verdict `written`. Check these with the command under Check for `source_statement`, not the generic one.

For a `source_depth` batch (prompt v1) the line carries `"frequency"` and `"duration"`, each an object or `null`, with the verdict `estimated` (at least one not null) or `no_basis` (both null), as the prefix describes. `frequency` is exactly `{"per", "typical", "confidence", "basis"}` (`per` one of `day`, `week`, `month`, `year`, `lifetime`; null when the task's `known_frequency` is not null); `duration` is exactly `{"value", "unit", "confidence", "basis"}` (`unit` one of `minute`, `hour`, `day`, `week`, `month`, `year`); `confidence` is above 0 and at most 0.8; `basis` is one line of words with no digit, percent sign, url or source name. Check these with the command under Check for `source_depth`, not the generic one.

For a `hetus_match` batch (P.LI140.8) the line carries `"activity"` (one activity code copied exactly from the prefix list, or `null`) and `"fit"` (`exact`, `broader`, or `null`) with the verdict `matched` (both given) or `none` (both null), and a one-line `reason` in words with no digit, percent sign, url, source name or length of time. You state no figure and no confidence: you classify only, and are never shown a figure. Check these with the command under Check for `hetus_match`, not the generic one.

For a `fine_audit` batch the line carries no extra keys: the verdict is one of the task's `allowed_verdicts` (`prune`/`keep`, `reparent:<id>`/`keep_provisional`/`prune`, `merge_into:<id>`/`keep_separate`) and the reason names what decided it.

For a `final_match` batch (LI.122, the only task that reads rarity research notes) the line also carries `"domains"`, `"roles"`, `"rarity"`, `"confidence"` and optionally `"new_domains"` as the prefix describes (domain ids from the task's shortlist only; rarity figures copied from the task's notes, never estimated) with the verdict `matched`.

For a `placement_judge` batch (LI.146) the line carries no extra keys: the verdict is one of the task's `allowed_verdicts` (`keep`, `replace:<id>` with an id of the task's `input.alternatives`, or `remove`), judged by each domain's description and not by shared words, and the reason is one line of words only (no digit, percent sign or url). Check these with the command under Check for `placement_judge`, not the generic one.

For a `statement` batch the line also carries `"statement"` (one line, as the prefix describes) with the verdict `written`.

For a `statement_rewrite` batch (LI.127) the line also carries `"rewritten"` (one line, as the prefix describes), `"confidence"` (strictly between 0 and 1) and `"class_kept"` (true) with the verdict `rewritten`.

For a `role_review` batch the line also carries `"agencies"` (one entry per role, as the prefix describes) with the verdict `reviewed`.

For a `prevalence` batch the line also carries `"prevalence"` (`{cohort, share_engaged, confidence, reason}` and no other key, never a source) with the verdict `estimated`.

For an `agency_judge` batch the line also carries `"agency"` (one of the five the prefix names) with the verdict `judged`.

For a `focus` batch the line also carries `"focus"` (one short phrase) with the verdict `found`, and no extra key with `absent`.

For an `event_type` batch the line also carries `"event_type"` (one drafted type, as the prefix describes) with the verdict `drafted`, and no extra key with `skip`.

For a `fine_expand` batch the line carries no extra keys but `name` with the verdict `rename` (the new phrasal name, one line, at most eight words); the other verdicts are `accept`, `reject` and `reparent:<field id>` (an id of the task's `fields`), and the reason names what decided it.

For a `blind` batch (pass 1 of two-pass extraction) the line also carries `"blind"` and `"relational"` as the prefix describes (free labels, no
domain ids); for a `map` batch (pass 2) it carries `"types"`, `"ranks"` and `"labels"` (ids from the pack in the prefix, one `labels` entry per blind
label of the task).

## Rules

- Judge each task on its own input alone. Do not use answers to earlier tasks, and do not guess what other variants
  said: variants of one input are answered independently on purpose.
- Judge each task on its own card; do not build a scoring table or script that assigns values in bulk. Many similar
  judgements (scores, ratings, placements) are answered one by one, reading each input; a lookup table you wrote
  once and applied to all measures your table, not the inputs.
- Use only information in the task and the prefix. If the input is insufficient, still give the best allowed
  verdict and say so in the reason.
- The verdict must be copied exactly from `allowed_verdicts`. Never invent a verdict.
- Never skip, merge or reorder tasks, and never add keys or extra lines beyond those above and those the prefix asks for (label_match tasks add `run_ref`; membership tasks add `types` and `other`; blind tasks add `blind` and `relational`; statement_rewrite tasks add `rewritten`, `confidence` and `class_kept`; final_match tasks add `domains`, `roles`, `rarity`, `confidence` and `new_domains`; label_map tasks add `matches` or `best_rejected`; domain_refine_events tasks add the keys their prefix lists; candidate_event_relevance tasks add `relevant`, `better_domain_hint` and `confidence`; candidate_event_rarity tasks add `picks`; event_type tasks add `event_type`; statement tasks add `statement` (and, from statement v3, `focus`); role_review tasks add `agencies`; focus tasks add `focus`; prevalence tasks add `prevalence`; agency_judge tasks add `agency`; map tasks add `types`, `ranks` and `labels`; membership prompt v3 tasks also add `ranks`, the fit record of the ranked stopping rule, as the prefix describes; extract prompt v2 rows each add `ranks`).
- Keep scratch files only in your own subfolder of the scratchpad, named after your batch file; never share filenames with other runs.
- Write nothing else to the answers file: no commentary, no code fences.

## Check

After writing, validate with the repository's validator (when you can run code):

```
python -c "import sys; from lifeimage.validate import validate_answers as v; \
b=open(sys.argv[1]).read().splitlines(); a=open(sys.argv[2]).read().splitlines(); \
e=v(b,a); print('\n'.join(e) or 'ok')" BATCH.jsonl ANSWERS.jsonl
```

For a `domain_refine_events` batch the generic validator rejects its extra keys; use instead `python3 tools/build_domain_refine_events_batch.py --check BATCH.jsonl ANSWERS.jsonl` (prints `ok` or one error per line).

For a `candidate_event_relevance` batch use `python3 tools/build_event_relevance_batch.py --check BATCH.jsonl ANSWERS.jsonl`.

For a `candidate_event_rarity` batch use `python3 tools/build_event_rarity_batch.py --check BATCH.jsonl ANSWERS.jsonl`.

For a `source_statement` batch use `python3 tools/source_first.py --check BATCH.jsonl ANSWERS.jsonl`.

For a `source_depth` batch use `python3 tools/source_depth.py --check BATCH.jsonl ANSWERS.jsonl`.

For a `hetus_match` batch use `python3 tools/hetus_match.py --check BATCH.jsonl ANSWERS.jsonl`.

For a `placement_judge` batch use `python3 tools/li146_placement_judge.py check BATCH.jsonl ANSWERS.jsonl`.

For a `bank_write` or `bank_label` batch (the training bank) the line carries the keys the prefix names (`statement` and `focus`; `acts` and `life_stage`). Check these with `python3 tools/bank_v5.py check BATCH.jsonl ANSWERS.jsonl`.

Fix and rewrite any line it reports. Reply with one line: the number of answers written and whether validation passed.

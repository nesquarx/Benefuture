# Fine level: candidate pool

Candidate fine domains (disciplines, occupation and skill groups, kinds of life activity) for the parent task
`fine_parent` v1. Built by `tools/fine_fetch.py` (public classifications, network) and `tools/fine_pool.py` (offline).

- `sources/<source>.jsonl`: classes of a public classification, trimmed (code, label, aliases, description, broader).
  `sources/network.json` records per source whether the fetch succeeded or was blocked.
- `candidates_v0.jsonl`: the deduplicated pool. Each candidate carries its sources (code, label, licence status),
  aliases, kinds and the label its source files it under (`broader_in_source`, a hint for the task).
- `pool_report.json`: every raw item accounted for (raw = pool + merged + dropped), licence status per source, network
  status, the Wikidata accounting (161 unmapped rows: class candidates and logged instance drops).

Sources and licence status (`verified` = statement read on a primary page; `unverified` = believed, not stated on the
pages read; `restricted` = a reservation of rights was read):

| source | classes used | licence | status |
|---|---|---|---|
| OpenAlex subfields | 252 | CC0 1.0 (believed) | unverified |
| ESCO / ISCO-08 minor groups | 130 | ESCO reuse with attribution, believed CC BY 4.0 | unverified |
| ESCO skill groups (depth 2) | 75 | as above | unverified |
| ICATUS 2016 divisions and groups | 221 | United Nations copyright, all rights reserved | restricted (reference use only) |
| Wikidata, unmapped labels in `data/public/` | 48 class candidates from 161 rows | CC0 1.0 | verified |
| cached answers (a domain stated missing) | 1 | project data | verified |

Normalisation is mechanical (`lifeimage/fine/normalise.py`): residual categories ("Other ...", "not elsewhere
classified") are dropped, a candidate that only restates a coarse domain is dropped, the rest merge by normalised label.
Each drop is listed in the report with its reason.

Next: run the batches (`python3 lifeImage/tools/fine_build_batches.py`, then the runner agent type on
`data/batches/fine_parent.v1.var{0,1,2}.part{n}.jsonl`), then `python3 lifeImage/tools/fine_apply.py` writes
`fine_v0.jsonl` (cards, level `fine`, status `score_only`) and `fine_v0_summary.json`.

## Audit (LI.84, task LI5a)

`tools/fine_audit.py run` audits `fine_v0.jsonl` by rule (`lifeimage/fine/audit.py`: class keywords on noisy sources, parent evidence for the unparented and sector-only
domains, near-duplicate names, granularity, naming) and writes, without changing v0: `audit_v1.json` (flags with rule id and evidence, resolutions, duplicates,
granularity per field and sector, naming, the 53 coarse duplicate candidates as merge proposals), `audit_v1.md` (counts against `audit_v1_predictions.md`),
`fine_v2_draft.jsonl` and `fine_v1_to_v2_migration.json` (every v0 id: kept, pruned or merged_into, with its reason; borderline items stay `pending_review`).
The borderline items are `fine_audit.v1` batches (`prompts/fine_audit.v1.md`; gitignored in `data/batches/`, copies and manifest in `data/answers/fine_audit_v1/inputs/`);
`tools/fine_audit.py ingest` applies the runners' verdicts and writes `fine_v2_reviewed.jsonl`, `fine_v1_to_v2_migration_reviewed.json` and `audit_v1_ingest.json`.

## Expansion (LI.86, task LI5b)

`tools/fine_expand.py run` finds the thin coarse fields (fewer than `fineexpand.thin_k` fine children by placement in `fine_v2_draft.jsonl`, or wave-1 event-thin with fewer than `fineexpand.gap_k`) and proposes
candidate subdomains for them only, from four sources (`lifeimage/fine/expand.py`): O*NET work activities (a pure task step is rejected by rule), the refinement log's leaf candidates, the wave-1 gap rows
(ATUS, ESCO, HETUS) and the sub-kinds each thin field's own description enumerates. Each candidate carries its sources and evidence, up to three parents with tie scores (the strongest is the placement, the others
`overlap` links), a phrasal name, and its nearest existing domains; duplicates of the v2 draft are dropped. Outputs: `expansion_v1_predictions.md` (written first), `expansion_v1.json`, `expansion_v1.md` (measured against the
predictions), `data/events/loop_targets_v1.json` (the generation loop's targets, `tools/generation_loop.py batches --targets`), and `fine_expand.v1` batches (`prompts/fine_expand.v1.md`: accept, rename, reparent, reject;
gitignored in `data/batches/`, copies, manifest and the source files read in `data/answers/fine_expand_v1/inputs/`). `tools/fine_expand.py ingest` applies the verdicts and writes `fine_v2_expanded_draft.jsonl`,
`fine_v1_to_v2_migration_expanded.json` (the v2 table plus one `new` row per added domain) and `expansion_v1_ingest.json` (false-rejection rates of the two probes). v2 and its migration are never changed.

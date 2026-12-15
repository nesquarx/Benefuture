# Fine expansion v1: predictions (LI.86, LI.54, task LI5b)

Written before `lifeimage/fine/expand.py` was run. Known at writing time, from reading the files only (not predictions): `fine_v2_draft.jsonl` has 1,597 fine domains; counting a domain
under every coarse field it has an upstream link to, 247 coarse fields have 0 (6 fields), 1 (31) and 2 (33) fine children, so 70 are under k = 3 (the governed `fineexpand.thin_k`);
the wave-1 gap report lists 26 unreached and 36 thin fields (event-thin, a different criterion); `onet_dwa.jsonl` has 2,087 detailed work activities (332 intermediate ones);
`candidates_v1.jsonl` has 4,996 `leaf_candidate` records; the harm fields are the union of the fields of `gaps.HARM_TYPES`.

Sources: `onet` (DWA mapped to a field by word overlap), `refinement` (leaf candidates of `data/refinement/candidates_v1.jsonl` whose strongest-tie parent resolves to a thin field),
`gaps` (unmatched ATUS, ESCO skills and occupation groups and HETUS rows of `gaps_wave1.json`, mapped by word overlap), and `description` (the sub-kinds a coarse field's own description
enumerates, e.g. "Shoplifting, burglary, robbery, vandalism", that no fine child covers: an extra source beside the three the task names, reported apart).

A prediction holds when the measured value is inside its range; a miss within a factor 1.5 of the range is near, a larger one a lesson.

| Quantity | Predicted | Range | Confidence |
|---|---|---|---|
| coarse fields with zero fine children (v2 draft) | 6 | exact | 0.99 |
| coarse fields under k = 3 children | 70 | exact | 0.99 |
| thin fields (under k, or wave-1 event-thin with under `fineexpand.gap_k` = 5 children) | 95 | 80 to 115 | 0.5 |
| harm fields (fields of the harm types) that are thin | 15 | 8 to 25 | 0.4 |
| DWAs rejected as pure task steps (no domain-bearing word left after generic verbs and nouns) | 45% of 2,087 | 30% to 65% | 0.5 |
| raw candidates before dedupe | 450 | 250 to 800 | 0.3 |
| near-duplicate rate against the v2 draft (share of raw candidates dropped for duplication) | 12% | 5% to 25% | 0.35 |
| candidates proposed (after dedupe, merge across sources, per-field cap `fineexpand.max_per_field` = 6) | 320 | 180 to 550 | 0.3 |
| share of proposed with a refinement source | 40% | 25% to 55% | 0.3 |
| share of proposed with a description source | 30% | 15% to 45% | 0.3 |
| share of proposed with an O\*NET source | 15% | 5% to 30% | 0.3 |
| share of proposed with a gap-row source | 12% | 4% to 25% | 0.3 |
| zero-child fields with at least one candidate | 5 of 6 | 4 to 6 | 0.5 |
| thin harm fields with a candidate or an explicit reason | all | exact | 0.95 (by construction) |
| runner batches (25 tasks each) | 13 | 8 to 22 | 0.3 |

Judgement: the O\*NET list is workplace tasks, so it should map mostly to work fields and add little to the life fields (eating, family, crime), where the refinement log and the descriptions
are the likelier sources; a field that no source reaches gets an explicit reason, not a padded candidate. Gaming: a looser tie floor or a higher per-field cap raises the count without adding
coverage, so the thresholds are governed and fixed before the run; the acceptance tests count fields reached, not candidates; the runners may `reject`, and an accepted candidate is a draft
domain, never a ratified one.

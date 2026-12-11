# Refinement wave 2 review (domain_refine_events v3, 192 tasks, Haiku, variant 0) and relevance pilot

Lead review, 2026-12-11. Answers: `data/batches/domain_refine_events.v3.wave2.part00..07.answers.jsonl`,
`data/batches/candidate_event_relevance.v1.pilot10.answers.jsonl`. Wave 2 holds 192 tasks, not 500: only 138 in-field candidates
remained after wave 1, and padding would break `refine.li130_share` 0.7. The sourced standards pool (339 rows, ISCED, ISCED-F,
ISCO-08, COFOG, FORD, UNESCO FCS, SHA 2011) feeds wave 3.

## Counts
- Verdicts: 109 new fine (57%; wave 1 51%), 36 re-parent, 25 alias, 22 reject. Multi-parent: 81 of 109 (74%; wave 1 75%).
- No URLs, no percentages. Naturalness is compressed further (0.85–0.92): uninformative, as in wave 1.

## Findings
1. Cross-wave duplicates: wave 2 tasks cannot see wave 1's promotions (not yet canonical), so "Investigative journalism"
   repeats wave 1's "Investigative reporting". Promotion must dedupe against earlier waves' proposals (alias to the earlier
   proposal when the concept is the same).
2. Alias answers with an upstream that omits the alias target ("Digital communication" → everyday conversation, upstream
   social media and telecom; "Preschool classroom" → early childhood education, upstream school education and childcare): an
   alias's upstream is the target's. The validator should flag the mismatch and promotion use the target.
3. The v3 alias boundary is used in the reasons ("same concept at the same granularity"; "narrower activity inside"), which
   is what it was for. Whether it raised agreement is the variant 1 test.
4. Credentials keep arriving (artist residency or arts grant, first aid certification).

## Relevance pilot (10)
9 relevant, all plausible; the one planted misfit (stargazing under Cosmology) is caught, with "Amateur astronomy" as the better
domain. One negative in ten is a weak test of discrimination; the 100 stage carries more of the queue's real misfits.

## Predictions for the next runs
- Wave 2 variant 1 agreement at least 75% (wave 1: 69.7%), P0.7: the stated boundary should cut the alias-vs-new splits.
- Relevance 100: between 5 and 25 flagged not relevant, P0.75.

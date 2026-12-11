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

## Outcomes (lead, after variant 1 and relevance 100)
- Wave 2 variant 1 agreement: 133 of 170 (78%) against at least 75% at P0.7: held. Wave 1 was 69.7%; the stated alias boundary is the
  likely cause, though one wave pair cannot separate it from wave 2's easier pool. 37 disagreements go to variant 2.
- Promotions over waves 1 and 2: 222 (one deduped to an earlier proposal), 4 uncertain cross-wave matches for the lead (decided:
  three aliases; mechanism in progress).
- Relevance 100: 5 flagged not relevant against 5 to 25 at P0.75: held, at the low edge. All five flags read correctly, and share
  one shape: the statement names an adjacent activity, not the domain's event (a report's effect, not the investigation; work
  using a degree, not the degree; court practice after admission, not the admission; learning a language, not linguistics;
  apprenticeship training without the completion certificate). Each carries a plausible better domain. Confidences sit at
  0.60 to 0.70, just above `relevance.min_confidence` (0.6); a misfit judged at 0.59 would pass silently, so the gate should
  be read with the confidence spread at the next stage, not only the count.

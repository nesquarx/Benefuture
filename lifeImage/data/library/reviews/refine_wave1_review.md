# Refinement wave 1 review (domain_refine_events v2, 100 tasks, Haiku, variant 0)

Lead review, 2026-12-11. Answers: `data/batches/domain_refine_events.v2.wave1.part0..3.answers.jsonl`
(commits 8736a8e, e92dc09, dbcd0d1, 2b95273). All four parts pass `build_domain_refine_events_batch.py --check`.

## Counts
- Verdicts: 51 accept_new_fine, 23 reparent_multi, 15 accept_alias, 11 reject.
- Multi-parent: 38 of 51 new fine domains have more than one upstream; 53 of 100 answers carry typed parents
  (via_competence 16, via_purpose 14, via_content 14, via_setting 7, overlap 2).
- LI.130 share: inputs held 72% in-field (governed `refine.li130_share` 0.7); accepted fine domains came out 82% in-field
  (academia 13, health 8, policy 8, education 6, arts 4, science 3; 9 outside).
- Candidate events: 275 (outcome 78, competence 73, content 43, setting 40, impacted 33, form 8); tracks high_value 135,
  universal_floor 120, negative_utility 20.
- No URLs, no percentages, no invented statistics; source hints name source classes only (as the prompt asks).

## Verdict quality
- Rejections are right: rooms (kitchen, home kitchen), media (internet), statuses or roles (student, litigant), umbrella
  time-use categories, one institute's prize. "Accreditation of a degree programme" was rejected as not placing a person.
  That is right for a domain, but accreditation weights a credential, so it belongs in the credential bank as a
  property of the issuing programme (LI.102), not dropped.
- Aliases are right in all 15 cases checked against the target descriptions.
- Credentials (LI.130) arrive as fine domains: bachelor's, master's, doctorate, thesis defence, transcript and grade
  average, honours, teaching licence, bar admission, apprenticeship certificate, civil service grade, security clearance,
  scholarship, research grant, postdoc, tenure-track appointment, patent inventorship, peer review. These are the
  document anchors for résumés, transcripts and background checks; most are credentials (events with an issuer)
  rather than domains, so promotion files them in both: a fine domain for the activity, and a credential type
  for the document.

## Defects
1. Track labels are noisy: "Designing research studies" (a thesis competence) is marked universal_floor; caring full-time
   for a spouse is marked high_value. The track is a lead-side decision from the domain's field (LI.125/130), so the runner's
   track is advisory and is recomputed at promotion.
2. Some typed parents are weak: peer review via_competence academic_dishonesty; personal care via_content sleep;
   hip hop via_content visual_arts is defensible (graffiti), the first two are not. Typed parents need the second
   variant's agreement like everything else.
3. Event–domain misfit: the "Cosmology" setting event is amateur stargazing (astronomy hobby). Promotion needs a
   relevance check of each candidate event against its domain.
4. Naturalness is compressed: values 0.7–0.9 only (0.85 most common), better than the pilot's flat 0.9 but
   uncalibrated; no statement was rated below 0.7. Treated as uninformative until an external check exists.
5. Style monotony: the same dozen given names recur (Priya 15, Amara 13). Harmless for refinement; the generation
   prompts should vary names by region.

## Decisions
- No answer is promoted on variant 0 alone (LI.126). Every non-reject answer (89) gets a second variant (variant 1,
  blind to variant 0). Promotion requires the same verdict, the same alias target or an upstream overlap of at least
  0.5 by weight, and both confidences above 0.5. Disagreements go to a third variant, then to the lead.
- Promoted candidate events enter the event candidate queue with their relation type and agency as proposals; their
  rarity is sourced (share of the whole known population, LI.111(1)) before the final matcher sees them.
- Early childhood joins the fields (LI.131): the next waves weight it with the others; arts stay at a lower weight.

## Second variant (variant 1, 89 tasks; commit 55698c2)
- Prediction (stated before the run): at least 70% of the 89 agree, P0.75. Measured: 62 of 89 agree (69.7%), a miss by one
  task; the prediction was sharp in the right place and slightly optimistic.
- Agreed: 45 new fine domains, 11 re-parentings, 6 aliases (`data/library/li130/promotion_proposals.jsonl`); 13 credential-type
  proposals. Typed parents survived on agreement in 11.
- Disagreements (27): 22 on the verdict, 5 on upstream overlap only (same idea, different parent weights). Of the 22, 14 are
  alias against new fine domain (Doctoral study, Live music, Language science, Routine check-ups, Digital literacy): the
  boundary between "the same concept as an existing domain" and "a narrower child of it" is under-specified in the prompt.
  Next waves state it (alias: same concept at the same granularity; new fine: a narrower activity inside the coarse one);
  the 27 go to a variant 2 on the unchanged prompt so the adjudication stays comparable.
- Field classification at promotion is noisy: "Pretend play and make-believe" gets no field (it is early childhood, LI.131);
  "Managing one's own time" and "Sharing meals at the table" are put in health and "Communication" in science, from keywords
  in the runner's reason. Fields should come from the agreed parents' fields first, keywords only as a fallback.
- Credential detection misses school report card, thesis defence, patent inventorship and security clearance; issued documents
  and recorded statuses (with an issuing body) count as credentials.

## S7 blind rerun and S1 rewrite pilot (commit 991a99b)
- S7: 65 reruns replaced the generic "actor" answers; 57 distinct specific roles (graduate 12, parent 4, ...), none generic.
- S1 pilot (11): the slash-pasted class labels are gone and the class noun is kept in all 11; the two weakest rewrites
  ("public-health researcher" dropping the clinician, "creative journalist") carry the lowest confidences (0.5–0.6), so the
  confidence is usable. Part0 (25) launched.

# Prevalence baselines (LI.101): predictions pre-registered before any Haiku run

Written 2026-12-05 on the build that produced `prevalence.v1.pr01` (10 tasks) and `prevalence.v1.pr02` (94 tasks, four batches of at most 25). Judged at
the ingest of pr01 and again at the ingest of pr02. Real-data pass: Eurostat HETUS tus_00age (retrieved 2026-12-05); the BLS American Time Use Survey
tables refused the request (HTTP 403 Access Denied) and are not used.

1. **Real-data coverage.** The reviewed HETUS mapping covers 3 of 107 types (2.8%): preparing a family meal, clearing up after a meal, talking and
   chatting. Confidence in the coverage figure: high (it is already built; the claim is that no further type fits a per-day participation rate without
   a stretch). Prediction for the rest: 104 types (97%) carry source kind `estimate`.
2. **Median confidence.** Haiku estimates: median 0.3, interquartile range 0.2 to 0.4, at most 10% of answers at the 0.5 cap, none rejected for a
   named source (the prompt forbids it). Real-data rows: median 0.5. Whole library: median 0.3. Confidence in these: medium (the cap is 0.5 and the prompt
   asks for 0.1 to 0.2 where regions differ, which most event types do). ETA: at the ingest of pr01 (10 types) for a first look, pr02 for the figure.
3. **Validity.** At least 95% of answers pass the validator at the first try (cohort among the type's life stages or `all`, share in (0,1], confidence
   within the cap); errors, if any, are cohort choices outside the type's stages. Confidence: medium-high.
4. **Cohort.** At least 80% of answers pick a stage rather than `all`; `all` goes to types listed for six or seven stages.
5. **Sanity anchors** (each is a pr01 task, so the first ingest can judge them; the share is of the answer's own cohort):
   - anchor A, a universal infant milestone, *saying first words* (`et.s02.0002`): cohort infancy, share at least 0.9. Confidence in the prediction: 0.9.
   - anchor B, a universal childhood event, *losing a milk tooth* (`et.s02.0030`): cohort middle childhood (or early childhood), share at least 0.9.
     Confidence: 0.85.
   - anchor C, a rare adult act, *making a legal decision in a case* (`et.s02.0080`): cohort adulthood, share under 0.05. Confidence: 0.85.
   - anchor D, a rare specialist act, *testing a site or material for environmental hazards* (`et.s02.0081`): share under 0.05. Confidence: 0.8.
   A miss on A or B (share under 0.8) would mean the estimate reads "ever" as "regularly"; a miss on C or D would mean it counts people who meet the act,
   not those who do it. Either is a prompt fix, not a ruling.
6. **Against the real rows (checked once the full library is in).** The estimate prompt, run on the three HETUS-covered types, is expected within 0.25 of the
   HETUS share (its cohort and daily framing differ), which would support the cap of 0.5 as roughly honest; this check is a later small run, not part of pr01
   or pr02.

A prediction that fails is recorded with its cause in `lifeImage/BACKPROPAGATION.md` before the prompt changes.

## pr01 verdicts (2026-12-05; 10 estimates ingested into `event_types_v3.jsonl`)

Anchors A-D all met: saying first words 0.95 (infancy), losing a milk tooth 0.95 (middle childhood), making a legal decision in a case 0.002
(adulthood), testing a site for environmental hazards 0.003 (adulthood). Confidence stays within the cap (0.15 to 0.5; the universal milestones
at 0.5, the region-dependent acts at 0.15). Radii move little against v1 (largest: posting on social media 0.35 to 0.42 as its share drops
0.7 to 0.4 of young adults).

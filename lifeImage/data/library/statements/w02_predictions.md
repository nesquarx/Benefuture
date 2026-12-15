# w02 predictions (pre-registered 2026-12-05, before the statements exist)

100 statements, writer statement.v2 (own act unmistakable), one perspective per library type not used in w01 (producer 42, participant 33,
subject 10, beneficiary 8, affected 7), extracted by blind.v8 (affected added) in four batches of 25. Confidence 0.6 each; ETA two hours.

1. Agency agreement overall at least 0.80, with its 95% interval reported (n = 100).
2. Producer agreement at least 0.90; subject at least 0.70; affected and beneficiary are the weakest (each under 0.70).
3. No more than 5 statements where a non-producer's form names making or running the thing (the w01 diner failure).
4. At least 95 of 100 statements validate on the first or second writer attempt.

## Verdicts (2026-12-05, after blind.v8 on the 100 statements; `w02.agency_check.json`)

1. Missed: agency agrees on 63 of 100 (Wilson 95% interval 0.53 to 0.72). Collapsing the classes does not rescue it: 64 with three classes
   (producer, participant, receiving), 79 with two (producer or not), so the main confusion is producer against non-producer.
2. Partly: producer 37/42 (0.88, under 0.90); subject 2/10 (missed); affected 0/7 and beneficiary 1/8 were the weakest as predicted.
3. Met: 2 statements where a non-producer's first form names making or running the thing (at most 5).
4. Met: all 100 validated with no writer fix.

Diagnosis (lead's reading of the 37 disagreements; an estimate, not adjudicated by a second reader):
- About 16 are truth-label faults in the library's role agencies or genuine overlaps: a teacher reviewing projects, an adviser, a helper reading
  with a sibling, an artist painting, a giver of pocket money and an employer hiring were labelled non-producers; learners in lessons were
  labelled subject; spectators, an audience and a family at a sports day were labelled affected where they take part as watchers.
- About 4 are writer drift: the statement for local residents, a site owner or a document owner narrates someone else's act, so the extractor
  follows that actor.
- About 8 are extractor faults: infants being fed or vaccinated read as participants; a visitor sitting with a new mother read as producer.
- The rest are borderline (a crawler, a carer holding a tricycle seat).
The extractor reads the most active entity in the text, and nothing tells it whose record the statement belongs to.

## LI.98 paired re-measure: predictions (pre-registered 2026-12-05, before blind.v9 runs on w02)

The same 100 w02 statements, extracted again by blind.v9 with each statement's focus (recovered by the `focus` task: fx01 gave 9 narrator and
1 named in 10), in four batches of 25. Truth is scored twice: the original library labels, and the reviewed role agencies (`role_review`;
the rr01 pilot changed 9 of 19 roles, mostly towards producer). Paired by statement against the v8 run. Confidence 0.6 each; ETA two hours.

5. v9 against the reviewed labels agrees on at least 0.80 (Wilson interval reported), at least 15 points above v8 against the original labels (0.63).
6. Most of the gain comes from the labels, not the extractor: v8 rescored against the reviewed labels gains at least 8 points over 0.63, and
   v9 gains at least 5 more over v8 on the reviewed labels (paired: v9-only agreements outnumber v8-only ones at least 2 to 1).
7. Subject agreement (reviewed labels) at least 0.6; the four writer-drift statements stay wrong under v9 (focus follows the text's narrator).
8. Every v9 answer names exactly one focus participant (structural; the validator enforces it).
Risk noted beforehand: the review leans towards producer for self-directed making (a child drawing, a pupil doing homework); if producer
agreement rises while subject and participant fall, that leaning, not the extractor, is the cause, and it goes to the author.

## LI.98 paired re-measure: verdicts (2026-12-05; `w02.agency_check.json`, `w02.agency_check.v9.json`)

5. Met: v9 on the reviewed labels agrees on 81 of 100 (Wilson 95% 0.72 to 0.87), 18 points above v8 on the original labels (0.63).
6. Met on the stated thresholds, but the extractor's share is not established: relabelling alone takes v8 from 0.63 to 0.76 (+13); v9 adds
   +5 on the reviewed labels (0.76 to 0.81), with v9-only against v8-only agreements at 9 to 4. Paired, that is 0.05 with standard error 0.036
   (z 1.4), under the z = 2 rule, so the gain from focus is not yet shown. On the original labels v9 scores 0.67 (8 to 4).
7. Missed: subject agreement is 2 of 8. Two of the drift statements stay wrong (the site owner and the technology users) and the roofing crew
   is a new miss.
8. Met: every v9 answer names exactly one focus participant (the validator enforces it).

Reading of the 19 remaining disagreements (lead's; not adjudicated by a second reader):
- About 7 are review faults, the leaning flagged beforehand: the review made a patient, a golfer, a conversation partner and a committee member
  producers, and a toddler at play a subject.
- About 3 depend on whether making something for oneself counts as producing (a child painting in an art lesson, a teenager writing travel notes
  for fun, a performer in rehearsal). This needs the author's ruling.
- About 5 are extractor faults on people acted on, who are read as taking part: an infant weighed, a retiree presented with a gift, a voice
  breaking, a grandchild cared for, and a visitor read as a producer.
- About 3 are writer drift (fixed by writer v3 from now on, and not testable on these statements).
Subject is the extractor's remaining weak class; the review needs a second reader before its labels serve as truth.

## Second reader under LI.99: predictions (pre-registered 2026-12-05, before agency_judge runs)

An independent Haiku judge (`agency_judge.v1`, LI.99 definitions: any made thing is production) reads each w02 statement with its focus,
blind to library labels and to both extractors. Pilot of 10 (7 v9 misses, 3 hits), then the other 90. Confidence 0.6; ETA one hour.

9. The judge agrees with v9 on at least 0.80 of the 100, and with the reviewed labels on less: the reviewed labels carry the review's
   producer leaning that LI.99 now partly endorses, so they gain on self-directed making but lose on the patient, the golfer and the like.
10. Of the 19 v9 misses, the judge sides with v9 on at least 8 and with the reviewed label on at most 7.
11. People acted on stay the weak class: where the judge says subject, v9 agrees on at most half.

## Second reader: verdicts (2026-12-05; `w02.judge.json`)

The judge agrees with v9 on 86 of 100 (Wilson 0.78 to 0.91), v8 79, the reviewed labels 87, the original labels 69.
9. Half met: judge against v9 at 0.86 (at least 0.80), but the reviewed labels agree with the judge as often (0.87), not less.
10. Half met: of the 19 v9 misses the judge sides with v9 on 8 and with the reviewed label on 9 (predicted at most 7).
11. Met: where the judge says subject, v9 agrees on 2 of 7.
Against the judge, v9 beats v8 by 0.07 (11 to 4, standard error 0.038, z 1.84): still under z = 2, so focus's gain is suggestive, not shown.
All 14 of v9's disagreements with the judge are v9 choosing `participant`, or a passive neighbour of it: 8 self-directed makers (LI.99 counts
them; v9's definition does not), 5 people acted on (examined, weighed, presented with a gift, a voice breaking), 1 owner read as affected.

## blind.v10 on w02: predictions (pre-registered 2026-12-05, before it runs)

blind.v10 = v9 plus LI.99's producer (anything made counts; reach is impact), subject cues, and "taking part is not the fallback". The same 100
statements and focus, four batches of 25, paired against v9; truth is the judge (`w02.judge.json`). Confidence 0.6; ETA one hour.

12. v10 agrees with the judge on at least 0.90, and beats v9 paired with z at least 2 (v10-only agreements clearly outnumber v9-only ones).
13. Subject agreement (judge's subjects) at least 5 of 7; producer at least 54 of 58.
14. The fix overshoots somewhere: at least 2 of the judge's 32 participants become producer or subject under v10 (overcorrection is the cost to watch).

## blind.v10 on w02: verdicts (2026-12-05; `w02.agency_check.v10.json`)

12. Missed: v10 agrees with the judge on 82 of 100 (v9 86). Paired, v10-only 7 against v9-only 11: a difference of -0.04 with standard error
    0.042 (z -0.95); no difference is shown either way.
13. Half met: subjects 5 of 7 (v9 2 of 7); producers 51 of 58 (predicted at least 54; v9 50).
14. Met, and larger than feared: 7 of the judge's 32 participants moved to producer, subject or affected (children playing shop, trading cards,
    a couple meeting, a parent on a park bench).
Reading: v10 trades errors rather than removing them. The subject cues work; "taking part is not the fallback" overshoots into producer for
play and social acts. The two versions disagree on 18 statements, which may be near the run-to-run noise of a single Haiku reading; that
noise has not been measured. Before any further prompt change, the noise floor is measured: v9 and the judge re-run on the same 100 statements
(fresh readings, same inputs), so a version difference can be compared with a same-version difference.

## Noise floor: predictions (pre-registered 2026-12-05, before the replicate readings)

A second, fresh reading of the same 100 statements by blind.v9 (`--tag rep2`, same inputs and focus) and by the judge (`aj03`), run through
the Haiku cloud dispatcher. Confidence 0.6; ETA one hour.

15. v9 against itself agrees on 85 to 92 of 100: same-version churn is 8 to 15 statements, so v9 against v10's 18 is at most modestly above noise.
16. The judge against itself agrees on at least 88 of 100.
17. The statements that churn are concentrated in the same classes as the version differences (participant against producer or subject).

## Noise floor: verdicts (2026-12-05; `w02.agency_check.v9.rep2.json`, `w02.judge.rep2.json`, run by the first cloud dispatcher)

15. Met: v9 against its own second reading agrees on 91 of 100 (churn 9). v9 against v10 churned 18, about twice the same-version churn,
    so the version difference is real in part, not noise alone.
16. Met: the judge against its own second reading agrees on 94 of 100.
17. Met: the churn sits in the same classes as the version differences (participant against producer 4, against subject 2, affected 2,
    beneficiary 1).
Consequence: one reading of v9 scores 0.83 to 0.86 against the judge, so v10's 0.82 is within one version's run-to-run spread; neither
version is shown better overall. A version comparison at this size needs at least two readings per arm, or a larger statement set (about
300 for a 5-point difference at z = 2). The judge is steadier than the extractor (94 against 91) and serves as truth for agency.

## 18. The ~300-statement comparison set (w03-w05), writer v3 (2026-12-06)

Set: w02 (100) + w03 (pilot, 10 unused type-role pairs) + w04 (96 unused pairs) + w05 (94 w02 pairs rewritten with seed 5). Purpose: v9 against v10
against the judge with two readings per arm, enough statements to resolve a 0.05 difference (the w02 noise floor showed single readings of 100 cannot).

Predictions for the w03 pilot (writer v3 first run), ETA this session, confidence 0.7:
- all 10 answers validate (focus present and matching the speaker or subject) on the first run;
- at least 8 of 10 statements put the perspective role's act in the speaker's or grammatical subject's mouth (lead reads them);
- no statement names the agency word (subject, producer, participant, beneficiary, affected).
Stage w04 runs only if the pilot meets the first two.

Verdict (w03 pilot): all 10 validated on the first run; 10 of 10 put the perspective's act with the speaker or subject (two borderline:
st.w03.0001, where the producer's act is reported through the lab's test, and st.w03.0009, where the mother is the grammatical subject of
the first clause and the learner of the second); no agency word appears. Met; w04 proceeds. Several written labels look doubtful on reading
(the carer clearing a crawling space labelled affected, the audience labelled affected): that is what the judge readings are for.

## 19. Readings over w03-w04 and w02 v10 rep2 (2026-12-06)

Arms: v9 and v10, two readings each; the judge, two readings; on w03+w04 (106 statements). Plus a second v10 reading of w02. Predictions,
ETA this session, confidence 0.6: (a) judge self-agreement on w03-w04 at least 0.90 (w02: 0.94); (b) v9 self-agreement at least 0.85
(w02: 0.91); (c) v9 and v10 agreement with the judge (mean of readings) within 0.05 of each other, the difference not significant at z 2
on 106 alone; (d) agreement with the written labels below agreement with the judge by at least 0.05, as on w02 (labels are a weaker reference).
The decisive comparison waits for w05 (about 300 statements in all).

Verdict 19 (w03-w04, n 106): (a) judge self-agreement 0.943, met; (b) v9 self-agreement 0.887, met; (c) failed: v10 agrees with the judge
0.835 against v9's 0.745, a difference of 0.090 (z 3.2, type-clustered z 3.2), larger than predicted; (d) met: agreement with the written labels
is 0.09 to 0.18 below agreement with the judge for both arms.

## 20. The ~300-statement comparison (w02-w05, n 300; `tools/agency_compare.py`, output `compare300.txt`)

Two readings per arm and two of the judge; agreement with the judge is the mean over the four reading pairs.
- Reproducibility: judge 0.943, v9 0.893, v10 0.903.
- Against the judge: v9 0.797, v10 0.841; v10 - v9 = 0.043, se 0.016 (z 2.7; clustered by type, 105 types, z 2.8). By set: w02 0.000,
  w03-w04 0.090, w05 0.037: the gain is real at z 2 but heterogeneous, so not yet at the z 3 or replication bar for a ratified claim.
- Where: v10 gains on statements the judge reads as producer (0.83 to 0.89), subject (0.60 to 0.75) and beneficiary (6 statements), and loses on
  participant (0.93 to 0.87). Its commonest misses: judge producer, v10 participant (19 of a reading's 48), and the reverse (9).
- The judge reads 59% of statements as producer under LI.99 (any made thing counts); agreement with the judge partly measures sharing that
  reading, and the judge itself is unvalidated beyond its reproducibility (author disputes remain the reference).
- Labels: the written labels agree with the judge 0.685 and with either arm about 0.67; they stay a weak reference (LI.98).

Decision: v10 stays the latest extractor. The LI.101 gate for the event-type reference bank (agency against the judge at or above the judge's
own reproducibility, 0.94) is not met at 0.84; the bank waits. Next: the producer-participant boundary, where most of the remaining misses are.

## 21. blind.v11 and agency_judge.v2 pilot (LI.104-105), w03 (10 statements), 2026-12-06

Predictions, ETA this session, confidence 0.6: (a) all 10 answers of each validate on the first run (agency_mix, weight_basis present and
consistent); (b) at least 2 of 10 events carry a two-entry mix, and every mix has a producer entry with a participant or subject entry;
(c) `weight_basis` is `production_share` on at least 8 of 10 (the w03 statements rarely claim decisiveness); (d) v11's heaviest agency agrees
with judge v2's on at least 8 of 10. Stage of 100 (w04) proceeds if (a) holds and (b) shows the mix is used at all.

Verdict 21 (pilot): (a) met, all 20 answers valid; (b) missed: no event in either reader carries a two-entry mix, though at least two
statements plausibly hold a part inside a larger production (st.w03.0001, rods made on the line then tested; st.w03.0005, desk work inside
the office's changed operations); (c) met, 10 of 10 production_share; (d) met, 9 of 10 agree (st.w03.0001: v11 producer, judge affected).
The mix mechanism is not shown working, so the stage of 100 waits. Next: a mechanism probe (CLAUDE.md, mechanism probes first): 10
lead-written synthetic statements, 6 with a part inside a larger production (some with decisiveness stated), 4 single-relation controls.

## 22. Agency-mix mechanism probe (`data/library/probes/agency_mix_probe.jsonl`, 10 lead-written statements), 2026-12-06

- blind.v11 (mix required): 5 of 6 mixed cases carry two relations, 4 of 4 controls one; causal basis on 1 of 2 decisive cases (the bond;
  the valve repair that freed the crane stayed a single producer relation). Mechanism shown working in the extractor. Weights under production
  share are uneven: a chapter of five 0.2 and the alto line 0.25 are proportionate, the lander's guidance code 0.6 and one wall of a hall 0.6 are not.
- agency_judge.v2 (mix optional): 0 of 6, twice: first because the answer schema rejected the keys (fixed, test added), then because an optional
  field is skipped. Fix: v2 now requires the mix (one entry of weight 1 for a single relation) and carries a mixed worked example. Rerun follows.
- agency_judge.v2 rerun (mix required): 5 of 6 mixed cases carry two relations (the alto line stayed single participant), 4 of 4 controls one,
  causal on 2 of 2 decisive cases; production-share weights proportionate (guidance code 0.25, one wall 0.15, a chapter of five 0.2). Mechanism
  shown working in both readers. v11's inflated weights match its own mix example (the lander's code at 0.7 producer); the example now reads
  0.8 participant, 0.2 producer under production share, with the causal alternative stated. The stage of 100 (w04) follows.

## 23. Stage of 106 (w03 rerun on the fixed prompts + w04), blind.v11 and agency_judge.v2, one reading each, 2026-12-06

Predictions, ETA this session, confidence 0.6: (a) all answers validate; (b) between 10% and 40% of events carry a two-entry mix in each reader
(the w03-w04 roles include many parts of larger productions: staff, classmates, players, volunteers); (c) causal basis on at most 15%;
(d) heaviest-agency agreement v11 with judge v2 at least 0.80 (v10 with judge v1 on these sets: 0.835); (e) mean mix overlap at least 0.75.

Verdict 23 (n 106, one reading each): (a) met, all valid; (b) missed: two-entry mixes on 0.9% of v11 events and 5.7% of judge v2 events,
below the predicted 10% floor; (c) met, no causal basis; (d) missed: v11 agrees with judge v2 0.736 (predicted at least 0.80); (e) missed,
mean mix overlap 0.741. v10 agrees with judge v2 the same 0.736, so v11 shows no gain over v10 against the new judge. The reference moved:
judge v2 reads 7 of judge v1's producers as participants (LI.104 working), and both extractors keep them as producers; the commonest
disagreements are producer and participant in both directions (7 each). On natural statements the mix is rare; on the probe it fires.
Decision: the remaining readings (w02, w05, second readings) wait. Next: read the 14 producer-participant disagreements and the judge's 6 mixed
events against LI.104-105, and decide whether v11's scale wording needs strengthening before spending the 600 further tasks.

## 24. Reading the stage-106 disagreements (18 producer-participant or mixed cases), 2026-12-06

- The judge over-applies LI.104 by reaching for a context the statement does not record: Mei chairing a panel read as participant in the
  conference; a solo floor routine at a meet read as participant in the sport; an invigilator read as participant in the sitting.
- The judge also misreads: the pupil doing sums with beans read as the one who taught (st.w04.0084); buying fittings or concrete blocks read as
  producer (st.w04.0025, st.w04.0086).
- v11 under-uses the mix where the statement names the shared production: a litter pick with a charity group (st.w04.0016), loading boxes in a
  move the removal firm made (st.w04.0033), reviewing a register someone else compiled (st.w04.0078).
- Agreement at 0.74 therefore reflects error on both sides; neither reader is a reference for the other on this boundary.
Decision: no v12 run yet. Both prompts need two clarifications, (1) the larger production must be one the statement records, never one it only
implies, and (2) a made part inside a production the statement names carries the mix; four borderline cases go to the author first
(a solo routine at a meet, chairing a panel, invigilating an exam, buying materials for one's own build).

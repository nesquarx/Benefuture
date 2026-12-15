# Bank review, final_match v2 stage 3 (lead, LI.122)

Answers on dev at `66ab8cd` (4 batches, 37 events: round 4's 30 plus the 7 stage 2 events re-matched on local's backfilled notes, `b182a82d`). The gates admitted 14, all map-complete. 7 of the 14 are re-matches; the other 7 are round-4 universal-floor events. None of the 16 high-value or 6 negative-utility events was admitted: rarity and depth fail on the notes' evidence. Prediction was 9–15 admitted (P0.75) and every admitted entry drawable (P0.85); both held. Intended recall was 0.99 and the check variant agreed on the top coarse domain in 0.92 of events. The 7 re-matches replace their stage 2 entries by id, with no duplicates.

## Findings

1. **Converted share not used (defect).** For r4.03 (preschool blocks), the notes state `share_pure` 0.0286, converted to the whole population (60.86% enrolment × a 4.7% preschool-age share). The entry carries 0.6086, the unconverted rate. The denominator gate passes on the conversion marker, but nothing makes the entry use the converted value. Fix: where the notes state a converted `share_pure` (cohort `all`), the entry's `share_pure` is that value.
2. **Proxy measures another class.** For r4.05 (studying with a friend after school), `share_pure` 0.91 is the share of US adults with a close friend. That is friendship in general, not this activity, and its population is adults for a school-age event. Held: the review action asks local for a per-person rate of the activity.
3. **Roles dropped (defect).** r1.12 (infant at family dinner) was admitted with no roles. Stage 2 gave it "infant diner", participant 1.0. An entry without relations is not a full bank entry (LI.120), so admission must require at least one role with an agency mix.
4. **Frequency.** r3.01 says "weekly household grocery bill", which is 1 a week, not daily. Corrected.
5. **Shortlist recall, again.** r3.10 (classroom) stays coarse-placed although `f.class_taking` exists; the stage 2 finding stands.
6. **High-value track.** 0 of 16 admitted. A note on direction goes to the author: the strict evidence gate meets the track where measurement is thinnest.

Accepted after fixes: r3.01 (corrected), r4.02, r3.10, r4.06, r3.20, r1.05, r3.17, r4.07, r4.08, r4.01, r3.31, plus r4.03 once its share is converted and r1.12 once its roles are restored or it is held.

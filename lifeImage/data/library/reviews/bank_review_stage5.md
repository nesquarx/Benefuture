# Bank review, final_match v2 stage 5 (lead, LI.122)

Answers on dev (16 batches, 190 events: round 6's 60 and round 7's 130; fine-children expansion on). The gates admitted 132, inside the predicted 95–140 (P0.75), and all 132 are map-complete. Agreement with intent was 0.68 on the top coarse domain; the check variant agreed with the main run on the top coarse domain in 0.81. The bank passes 100 entries with this stage, so this review completes LI.122's first-100 personal review. The next milestone is 50 random entries at 500.

## Findings

1. **Statements are good.** Round 7's statements came after LI.127 and local's linter, and none trips the class-label paste pattern. They are natural concrete acts, with ages stated where context matters.
2. **Flow counted as stock (direction).** 30 once-in-a-life events carry an annual incidence as their share and "per year" as their frequency: 27 graduations and vocational diplomas, r6.002 (school graduation) and r6.016 (palliative care). One example: a master's degree in mechanical engineering at 0.000261, "116,989 graduates / 448M a year". Pure rarity is the share of the population who have had the event (the stock, as r4.08 weddings and r4.15 physicians use). Frequency is once per lifetime; the ceremony being annual does not make the person's graduation yearly. The flow understates the share by roughly the number of cohorts alive, far beyond the gate's ×2. All 30 are held until local restates them as stock shares.
3. **Relations confidence is miscalibrated (direction).** Round 7 tasks carried only a generic "actor" role. The runners then assigned agencies loosely while clearing the 0.7 relations gate (3.7% failed it). There were three patterns:
   - consumption read as production (r7.008, r7.028, r7.009, r7.029, r7.037), corrected to participant;
   - active solo acts read as things that happen to the person (ironing, gardening, hiking, studying, scheduling, listing an item: r7.001, r7.017, r7.021, r7.013, r7.024, r7.027), corrected to producer 0.7 / participant 0.3;
   - solo routines given producer 1.0 (r6.024, r6.060, r7.002, r7.007, r7.039–r7.043, r7.046), corrected to 0.7 / 0.3 (LI.114).

   Also corrected: r7.023 (rent transfer, an exchange) and r7.044 and r7.045 (a patient in a session). 24 corrections in all. The root fix is upstream: carry the blind extractor's role names into tasks, and add a relations second opinion (the agency judge) whose disagreement sends the field to candidates.
4. **Proxy.** r6.010 (weekly sportsbook betting) uses 48% of UK adults gambling in any form in four weeks. Held.
5. **Coarse-only placements.** 43 of 132, mostly vocational diplomas, health self-care and civic acts, a sign of thin fine coverage in those areas. Refinement should add fine domains there (LI.128's joint refinement batches fit).
6. **Consistency.** Cooking a meal stays producer, an outcome (r4.02 precedent). Care acts are producer (LI.114).

After review: 101 stage 5 entries (132 admitted, minus 31 held, with 24 corrections), and 191 in the bank.

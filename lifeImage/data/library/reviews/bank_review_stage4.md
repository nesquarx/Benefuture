# Bank review, final_match v2 stage 4 (lead, LI.122)

Answers on dev at `4e46f03` (14 batches, 160 events: round 5's 150 plus re-matches of r4.05, r4.10–r4.15, r4.27, r4.29 and r4.30, on local's T1-checked notes). The shortlist had the fine-children expansion on: recall of the best fine child of the intended coarse domain was 0.80, up from 0.64.

The gates admitted 72, inside the predicted 70–105 (P0.75), near its floor. 68 are map-complete; the prediction that every admitted entry would be drawable (P0.85) failed. Agreement fell: with intent 0.74 (stage 3: 0.89), check variant on the top coarse domain 0.79 (0.92). Round 5's occupational events cluster in a few broad coarse domains, so the variants split weight differently. 5 entries were placed by coarse domains only.

## Findings

1. **Admitted but not drawable (defect).** r4.27, r4.29, r5.140 and r5.141 have no frequency or duration, because depth failed its gate. LI.120 says the bank holds only drawable entries, so admission must require all four map-ready parts. Until then they go to candidates.
2. **Inferred group context (direction).** r5.023 (walking for daily mobility) restricts the 15.9%-per-day walking rate to adults 65 and over (1.7%). The statement states no age; "Margaret" and "gentle" were read as old age. Group context enters only as stated (LI.111(3)). Held. Local restates it at the whole-population walking rate, with age shares as privilege inputs.
3. **Mechanically awkward statements (LI.127).** Most round 5 occupational statements paste the registry class into the sentence. Examples: "spent the afternoon working as a physical science or engineering professional", "as a graphic, print, or handicraft specialist", "works tirelessly working as a hospitality service worker". The classes and rarities are sound, so the entries stay, but the statements must be rewritten as natural concrete acts, and the linter must reject class-label pastes ("working as a X or Y professional", slashes, "and/or" lists). These were generated before LI.127 (2026-12-10). A rewrite changes the `bank_id`; domains and rarity carry over unless the act changes.
4. **Relations.** r5.052 (refilling livestock water at dawn, a daily routine) is a solo routine, so LI.114 gives producer 0.7 and participant 0.3, not producer 1.0. Corrected. r4.15 (board certification) is now producer 0.6, which resolves the stage 3 note.
5. **Rarity proxy.** r4.27 (target of a coordinated doxxing campaign) still uses false rumours among teens (22% of 12–17, 2.16% of the population). That omits adults and measures a milder class. Held until local finds a per-person rate for severe online harassment across ages (Pew adults: 25% severe).
6. **Near-duplicates.** r5.132 and r5.098 (criminal and civil judges) share one occupational rate, 0.000184. Refinement should merge them or split the rate.
7. **Known gaps.** There is still no eating fine domain (r5.001 is coarse-placed). r5.091 (hospital administrator) is placed only under management, with no healthcare domain.

Accepted: the other 66 entries, including the r4.15, r4.30, r4.05 (not admitted) and r4.10–r4.14 re-matches as gated. After fixes, 66 enter from stage 4: 72 admitted, minus 4 not drawable and 2 held. The correction is r5.052.

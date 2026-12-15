# Bank review, final_match v2 stage 2 (lead, LI.122)

Answers on dev at `d59017b` (4 batches, 44 events). The gates admitted 15 entries, all map-complete. The other 29 went to candidates: 23 on rarity, which the notes' evidence bounds (LI.124); 3 with no radius input; the rest on frequency, duration or domains. Prediction was 13–22 admitted (P0.75) and every admitted entry drawable (P0.85); both held. Intended-domain recall was 0.86 and the check variant agreed on the top coarse domain in 0.89 of events.

## Findings on the 15 admitted

1. **Rarity denominators (direction).** LI.111(1): pure rarity is the class's share of the known population. Seven entries rest on a subpopulation whose ratio to the population exceeds the rarity gate's ×2 tolerance. These are held as candidates, reason `denominator`:

   | Entry | Denominator |
   |---|---|
   | r3.01 (card at checkout) | point-of-sale transactions, not people; incommensurable |
   | r3.17 (olive harvest) | the employed |
   | r3.20 (sergeant) | the labour force |
   | r3.31 (clerk) | the employed |
   | r1.05 (infant checkup) | children aged 0–17 |
   | r3.10 (classroom) | primary-age children |
   | r1.12 (infant at dinner) | parents' children |

   Adult denominators (15+, 16+, 16–74, 18+) are within ×2 of the population and stay. The subpopulation shares are valid privilege inputs (`share_global_by_stage`, `context_rates`). The fix belongs in the sources: notes carry a structured denominator with its share of the population, and the ingest checks it deterministically. The request goes to local.
2. **Relations.** r2.06 (daily tablet) is a solo routine, so LI.114 gives producer 0.7 and participant 0.3, not producer 1.0. Corrected. r3.16 (unpacking after relocation) is a task with an outcome, so producer stays.
3. **Frequency.** r3.03 says "every Tuesday", which is 1 a week, not 2. Corrected. (r3.01's "weekly bill" read as daily is moot while it is held.)
4. **Shortlist recall.** Two of the three coarse-placed entries had fitting fine domains the shortlist never offered: r2.08 (live music: `f.concert`, `f.art_attending_performing`) and r3.10 (`f.class_taking`). The runners' `no_fine_reason`s were honest given the shortlist. These entries stay coarse-placed. The refinement mechanism re-places them, and a recall probe goes on the matcher's list. r1.12 (infant meal) is a real gap: no eating fine domain exists.
5. **Near-duplicates.** r2.10 and r3.03 (visiting an elderly mother) are one class with two rarity sources (EU 14.8%, US 24%). Refinement should merge them; both stay meanwhile.
6. **Accepted as they stand:** r2.08, r1.11, r3.16, r2.10, r3.03 (corrected), r2.06 (corrected), r3.23, r3.26. 8 entries are written.

## Held candidates

The 29 gate holds were inspected by field. None was a wrongly failed gate: confidence caps follow the notes' source confidence, as designed. The notes evidence remains the binding constraint on admission.

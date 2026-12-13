# LI.141(c) outside-group and LI.142 derivation pilots (candidate_event_rarity.v3), lead review 2026-12-13

Runs: four Haiku runners, 10 tasks each (outside10, outside10v1, deriv10, deriv10v1). All validated; answers were written out of task order (reordered by task_id before scoring).

## Outside-group (rest of the population for the 11 adults-only entries)
- 9 approximated, 1 no_basis per variant; the variants agree within x2 on 7 of 9.
- They agree on the wrong quantity: estimates 0.04-0.60 of the whole population, where the outside group (under 16 and over 74) is about a quarter of it; 6 of 9 exceed that bound. The runners restated the adults' rate (an online purchase sibling at factor 1) and ignored the card's restatement.
- Lead prediction (P0.7: at least 7/10 reasoned answers, at least 6 agreeing within x4) held on its letter and missed on substance: none of these is usable.
- Fix: ask for the rate within the outside group (share of that group), give anchors measured on children and older people where the registry has them, let code multiply by the group's population share, and refuse an outside part above the group's share.

## Derivation (10 held-out LI.139 pilot events)
- 0 derivations in either variant: 9 similarity estimates and 1 no_basis each. The cards carry only anchors (class shares); no registry totals or composition shares, so there is nothing to compose. The derivation path needs cards that offer registry figures.
- As similarity estimates scored against truth: within x2 3/9, within x4 6/9 (Wilson 35-88%), median signed error -0.75 log2 (underestimates), mean claim 0.48.
- Lead prediction (P0.6: at least 5 valid derivations) missed: 0.

## Process finding
- A local full-suite run left the four tracked v3 pilot batch files rewritten with different task ids for 3 tasks (anchor sampling not stable or a test writes tracked batches); restored from git. To trace: no test may write tracked batch files, and batch builds must be deterministic.

## v4 pilots (redesigned cards), lead review 2026-12-13
- Outside group (rate within under-16s and over-74s, scaled by code): 9 approximated + 1 no_basis per variant; all 18 estimates pass `rarity_gates.checked_outside_part` (within-group rates 0.007-0.31, whole-population parts 0.001-0.09); variants agree within x2 on 7 of 9 (r3.01 x2.5, r3.03 x2.06 apart). Lead judgement: plausible this time (children and the very old buy online, use banking apps, etc. far less than adults). Not yet ingested into `data/library/li141/outside_approx.json`.
- Derivation: 3 derivations appeared (2 in v0, 1 in v1), exactly on the 2 events judged composable by structure. Against held-out truth: cev.0cddca157f8c90bf.00 0.163 and 0.204 vs 0.186 (x1.14, x1.10); li119.r6.052 0.315 vs 0.595 (x0.53). All within x2; assumptions are stated in words and sensible (an alarm habit is a part of tablet takers; 15+ standing in for 18+).
- Similarity estimates on the other events: within x2 2/7, x4 4/7, median signed error -0.61 log2 (underestimates again).
- Finding: an uncalibrated derivation reports confidence_x4 0.9 (`v0-uncalibrated-derive`, a log-normal model), which would pass the approximated gate (0.8) with no back-test; LI.139/LI.142 ask for calibration by back-test, and uncalibrated approximations are capped below the gate. To fix: cap uncalibrated derivations below the gate until a derivation back-test exists.

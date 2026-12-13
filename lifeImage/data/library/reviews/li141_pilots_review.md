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

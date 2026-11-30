# Weak associations (LI.78): diagnosis and pre-registered predictions

Registered before the cross-event run (the commit of this file precedes the measurement). Tool: `lifeimage/weak_assoc.py`; counts: `lifeimage/cooccurrence.py` (`basis="cross"`).

Diagnosis (static, no fix measured yet; kind rates from a 7,000-person world, seed 1): every rejected pair is made inside one or two hand-set kind membership lines.
Top 30 of `life_cooccurrence_v1.json`: 29 hand bundles, 1 near-duplicate pair; top 100: 91 hand bundles, 2 near-duplicates, 7 cross-event, 0 chance (details in `weak_assoc_scrutiny.md`).

Fix 1 (cross-event support): a pair counts in a person-year only when different events touch its two fields; field counts, lift formula and the governed minimum support stay.

Predictions (confidence 0.7 as one bundle; each judged separately; ETA: the scale run in under 10 minutes):
1. Of the six rejected pairs, at most one is in the top 30 by cross-event lift (now 6 of 6, ranks 21 and 26 to 30). Gambling with sport spectating and arts with history of science have no other kind naming either field, so their cross support is only a repeat of one kind within a year (expected under 3 person-years: the pair disappears).
2. No pair of the new top 30 has a containment of 1.0 through a single kind (the structural effect), and the share of hand bundles in the top 100 falls from 91% to under 30%.
3. Pairs at cross support >= 3 cover 30% to 42% of all 30,381 pairs (current 40.6%: the within-event pairs are 2.1% of pairs, so most coverage is cross-event already).
4. The new top 30 are weaker in support than the old: median support below 200 (old: 8,434), so lift needs a chance floor beyond 3 (a shuffled null reaches lift 14 at support 3); this is a finding, not a fix built here.
Counterexample: the shuffled-touches null (event structure kept per person-year) gives a top cross-event lift of at least 10 at support 3 and under 3 at support >= 50.


## Outcome (seed 1, 70,000 people over the seven calibration countries, 166 s; the `any` counts reproduce v1 exactly)

| # | Prediction | Measured | Verdict |
|---|---|---|---|
| 1 | at most one of the six rejected pairs in the top 30 | none (cross lift: gambling-sport spectating 0.99, arts-history 1.13, home energy-emergency 1.86; the three skilled-trades pairs have cross support 0) | met, but for a different reason on two pairs: a kind repeated within a year gives cross support 81 and 151 person-years (not under 3), at lift near 1, so the pair still drops out |
| 2 | hand bundles under 30% of the top 100, none through one kind in the top 30 | hand bundles 8% (2 of the top 30, both through two kinds), cross-event 92% | met on the share; the new top 30 is not meaningful (below) |
| 3 | cross coverage at support >= 3 between 30% and 42% | 40.4% (12,278 pairs; v1 any-touch 40.6%); >= 10: 38.6% | met |
| 4 | median support of the new top 30 below 200 | 3,076 | not met: the new top is not rare-field chance |

Finding: the cross-event basis removes the bundles but exposes the next generator artefact. Thirteen of the new top 30 pair fields reached only by the annual survey-reference kinds (`domains.ANNUAL`, `voting`, `religious_service`: cinema, sports event, caregiving, volunteering, active citizenship), which `domains._annual` draws inside the same few sampled occasion years per person, so they co-occur by construction (eldercare with gambling, lift 36; cultural visits with gambling, 24). Most of the rest follow the generator's offence chain (`suspected_offence` then `conviction` in one year, the conviction line naming `c.rites_of_passage`, `c.incarceration`, `c.reputation_gossip`): drug crime with rites of passage, lift 42. Both are one-line hand-set structures, not life-level association. The shuffled-touches counterexample under the cross basis was not run: the finding above makes it moot until the occasion-year bunching is handled.

Not built, proposed (`weak_assoc_scrutiny.md`): lift conditional on occasion years for the annual kinds; kind memberships from the tuned extractor; review of the hand-set lines that bundle unrelated fields.

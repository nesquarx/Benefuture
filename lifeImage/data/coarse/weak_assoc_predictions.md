# Weak associations (LI.78): diagnosis and pre-registered predictions

Registered before the cross-event run (the commit of this file precedes the measurement). Tool: `lifeimage/weak_assoc.py`; counts: `lifeimage/cooccurrence.py` (`basis="cross"`).

Diagnosis (static, no fix measured yet; kind rates from a 7,000-person world, seed 1): every rejected pair is made inside one or two hand-set kind membership lines.
Top 30 of `life_cooccurrence_v1.json`: 29 hand bundles, 1 near-duplicate pair; top 100: 91 hand bundles, 2 near-duplicates, 7 cross-event, 0 chance (details in `LOOP.md` sibling note `weak_assoc_scrutiny.md`).

Fix 1 (cross-event support): a pair counts in a person-year only when different events touch its two fields; field counts, lift formula and the governed minimum support stay.

Predictions (confidence 0.7 as one bundle; each judged separately; ETA: the scale run in under 10 minutes):
1. Of the six rejected pairs, at most one is in the top 30 by cross-event lift (now 6 of 6, ranks 21 and 26 to 30). Gambling with sport spectating and arts with history of science have no other kind naming either field, so their cross support is only a repeat of one kind within a year (expected under 3 person-years: the pair disappears).
2. No pair of the new top 30 has a containment of 1.0 through a single kind (the structural effect), and the share of hand bundles in the top 100 falls from 91% to under 30%.
3. Pairs at cross support >= 3 cover 30% to 42% of all 30,381 pairs (current 40.6%: the within-event pairs are 2.1% of pairs, so most coverage is cross-event already).
4. The new top 30 are weaker in support than the old: median support below 200 (old: 8,434), so lift needs a chance floor beyond 3 (a shuffled null reaches lift 14 at support 3); this is a finding, not a fix built here.
Counterexample: the shuffled-touches null (event structure kept per person-year) gives a top cross-event lift of at least 10 at support 3 and under 3 at support >= 50.

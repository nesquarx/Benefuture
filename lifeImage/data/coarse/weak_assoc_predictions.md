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

## Fix 2, Shuffled-Null Floor, and LI.79 Directed Lift: pre-registered predictions (2026-12-03)

Registered before measuring on the 14,000-person (2,000 per region × 7 regions, seed 1) run:
1. Conditioning annual-dominant pairs on occasion person-years (`condition_occasion=True`) drops the share of annual-kind pairs in cross-event top-30 lift from 13/30 (measured in v1 cross) to <= 3/30.
2. Under a within-person / slot-preserving shuffled null at `basis="cross"` (`shuffled_null_cross`), 99th-percentile false lift at support 3–4 exceeds 3.0 and drops below 2.0 by support >= 10.
3. Windowed directed temporal lift (`directed_lift`, `w = 5` years, LI.79 Step 1) recovers known generator causal chains (e.g. education progression, marriage -> childbirth, suspected offence -> conviction) with directed lift > 2.0 and forward asymmetry > 0.65, while simultaneous bundles have 0 strict directed support (asymmetry undefined / no direction).

### Outcome (seed 1, 14,000 people: 2,000 per region × 7 regions; 304,696 person-years, 23,264 occasion person-years)

| # | Prediction | Measured | Verdict |
|---|---|---|---|
| 1 | annual-kind pairs <= 3/30 of conditioned top-30 | `0/30` conditioned vs `25/30` unconditioned | **met** |
| 2 | shuffled-null cross p99 > 3.0 at 3–4, < 2.0 by support >= 10 (`20` shuffles) | `3–4` p99 = `11.34` (max `21.51`); `5–9` p99 = `5.81`; `10–19` p99 = `3.87`; `20+` p99 = `4.14` (`recommended_min_support: null`) | **split** (tail > 3.0 met; `< 2.0` at `>= 10` **not met** — rare-field variance persists at `20+` without an expected-count/z-score floor) |
| 3 | `directed_lift` (`w = 5` yr) recovers causal chains (`lift > 2.0`, `asym > 0.65`) and drops simultaneous bundles | `c.birth_of_child -> c.public_health_science` lift `127.52` (asym `0.996`), `c.pregnancy_birth -> c.public_health_science` `107.69` (asym `0.997`), `c.drug_crime -> c.rites_of_passage` `70.75` (asym `0.811`); recurring symmetric states (`c.counselling_therapy <-> c.domestic_abuse`) sit at `0.500` | **met** |

Note: conditioning annual-dominant pairs removed all `25/30` pure-annual pairs from top 30, while mixed rare pairs like `c.cybercrime - c.gambling` (support `3`, lift `17.84`) remain until `min_support` or an expected-count floor rises above `3` (`shuffled_null_cross` `3–4` p99 = `11.34`).

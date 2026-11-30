# Life-level co-occurrence: pre-registered predictions

Registered before any run at scale (the commit of this file precedes the scale run). Tool: `lifeImage/lifeimage/cooccurrence.py`; output `data/coarse/life_cooccurrence_v1.json`.
Design: synthetic people from the event generator (`lifeimage/eventgen`); each event touches the coarse fields named by its memberships (fine domains rolled up to their coarse parents);
a person-year is the unit (events grouped by the year of their valid time); a pair's support is the number of person-years that touch both fields. Dice and lift are reported beside the raw count; lift only from the governed minimum support.

Scale run: 70,000 people over the seven calibration regions (KEN, IND, DEU, BRA, USA, CHN, EGY; 10,000 each) if it finishes in under 10 minutes, else 30,000 (three regions, 10,000 each); seed 1; a replication on seed 2 for the stability of the ranking.

Predictions (confidence 0.6 as one bundle; each judged separately):
1. Field-pair coverage with support >= 3 is >= 38% of all 30,381 pairs (the wave-1 sizing measured 40.6% at 30,000 people over three regions; the cap is 42.9% with 162 reached fields).
2. No field outside the generator's 162 reached fields (`data/events/coverage_v1.json`) gets any pair. Structural: a pair needs an event membership, so this must hold in every seed.
3. The strongest-lift pairs are recognisably related on inspection (the top 30 are listed in the outcome below for the author to judge; my own reading is stated, the author's stands).

Counterexample (probe): shuffling field touches among person-years (keeping every field's frequency and every person-year's size) must drive the top lift of supported pairs to near 1.
ETA: the probe in seconds, the scale run in under 10 minutes. Verdicts are recorded under Outcome after the run.

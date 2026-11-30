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


## Outcome (commit `79eed89`, seed 1, 70,000 people over the seven calibration countries, 10,000 each)

Runtime 79.4 s on one core (under the 10-minute bar, so the 70,000 design ran); 4,408,943 events, 1,521,282 person-years. Replication on seed 2 (79.7 s): pair coverage at support >= 3 is 40.1% (seed 1: 40.6%); the lift of the 12,114 pairs supported in both seeds has Spearman 0.990 (Dice 0.999); the top 30 by lift are the same 30 pairs in both seeds.

| Prediction | Measured | Verdict |
|---|---|---|
| Pairs at support >= 3 cover >= 38% of all 30,381 pairs | 40.6% (12,327); support >= 1: 41.5%; >= 10: 38.8%; cap with 162 fields 42.9% | met (seed 2: 40.1%) |
| No field outside the 162 reached fields gets a pair | 162 fields touched, all in the 162 of `coverage_v1.json`; none outside (also a test) | met (structural) |
| Strongest-lift pairs recognisably related | top 30 below; my reading: 24 of 30 clearly related, 6 weaker (marked), the author's judgement stands | partly met, author to judge |

Counterexample (probe, 450 people): shuffling field touches among person-years (frequencies and person-year sizes kept) leaves a top lift of 14.1 at the governed support of 3 against 365.7 for the real lives, and 2.7 against 134.7 at support >= 50. So the lift near 1 holds only where chance is rare: at support 3, a chance pair of two rare fields still reaches a lift of about ten, which `cooccurrence.min_support` does not prevent. Read lift together with support (the combined view uses Dice, which is less exposed).

Top 30 by lift (support >= 3; ties by support then names):

| # | Field A | Field B | Support | Dice | Lift |
|---|---|---|---|---|---|
| 1 | `c.cybercrime` | `c.cybersecurity` | 102 | 1.000 | 14914.5 |
| 2 | `c.cybercrime` | `c.online_harassment` | 102 | 1.000 | 14914.5 |
| 3 | `c.cybercrime` | `c.stalking_privacy` | 102 | 1.000 | 14914.5 |
| 4 | `c.cybersecurity` | `c.online_harassment` | 102 | 1.000 | 14914.5 |
| 5 | `c.cybersecurity` | `c.stalking_privacy` | 102 | 1.000 | 14914.5 |
| 6 | `c.online_harassment` | `c.stalking_privacy` | 102 | 1.000 | 14914.5 |
| 7 | `c.border_migration_admin` | `c.housing_search` | 3,814 | 1.000 | 398.9 |
| 8 | `c.border_migration_admin` | `c.identity_change` | 3,814 | 1.000 | 398.9 |
| 9 | `c.border_migration_admin` | `c.migration` | 3,814 | 1.000 | 398.9 |
| 10 | `c.border_migration_admin` | `c.moving_relocation` | 3,814 | 1.000 | 398.9 |
| 11 | `c.housing_search` | `c.identity_change` | 3,814 | 1.000 | 398.9 |
| 12 | `c.housing_search` | `c.migration` | 3,814 | 1.000 | 398.9 |
| 13 | `c.housing_search` | `c.moving_relocation` | 3,814 | 1.000 | 398.9 |
| 14 | `c.identity_change` | `c.migration` | 3,814 | 1.000 | 398.9 |
| 15 | `c.identity_change` | `c.moving_relocation` | 3,814 | 1.000 | 398.9 |
| 16 | `c.migration` | `c.moving_relocation` | 3,814 | 1.000 | 398.9 |
| 17 | `c.construction_trades` | `c.manufacturing` | 8,434 | 1.000 | 180.4 |
| 18 | `c.construction_trades` | `c.occupational_safety` | 8,434 | 1.000 | 180.4 |
| 19 | `c.manufacturing` | `c.occupational_safety` | 8,434 | 1.000 | 180.4 |
| 20 | `c.bereavement` | `c.death_dying` | 9,327 | 1.000 | 163.1 |
| 21 | `c.gambling` | `c.sport_spectating` | 11,180 | 1.000 | 136.1 |
| 22 | `c.language_learning` | `c.vocational_training` | 5,557 | 0.653 | 132.6 |
| 23 | `c.business_administration` | `c.entrepreneurship` | 12,961 | 1.000 | 117.4 |
| 24 | `c.business_administration` | `c.informal_gig` | 12,961 | 1.000 | 117.4 |
| 25 | `c.entrepreneurship` | `c.informal_gig` | 12,961 | 1.000 | 117.4 |
| 26 | `c.arts_humanities_studies` | `c.history_science` | 14,266 | 1.000 | 106.6 |
| 27 | `c.construction_trades` | `c.skilled_trades` | 8,434 | 0.740 | 106.0 |
| 28 | `c.manufacturing` | `c.skilled_trades` | 8,434 | 0.740 | 106.0 |
| 29 | `c.occupational_safety` | `c.skilled_trades` | 8,434 | 0.740 | 106.0 |
| 30 | `c.home_energy_utilities` | `c.public_safety_emergency` | 2,019 | 0.237 | 101.5 |

Reading: ranks 1-6 are one clique (cybercrime, cybersecurity, online harassment, stalking and privacy; related), 7-16 another (border and migration administration, housing search, identity change, migration, moving; related), 17-19 and 27-29 construction, manufacturing, occupational safety, skilled trades (related), 20 bereavement and death (related), 22 language learning and vocational training (related), 23-25 business administration, entrepreneurship, informal gig work (related). Weaker: 21 gambling and sport spectating (one event kind names both), 26 arts and humanities studies and history and science (one study kind), 30 home energy and utilities and public safety and emergency. Most top pairs have Dice 1.0: the two fields are named by exactly the same event kinds, so they are within-event cliques; the top of the lift list shows what the generator's kinds bundle, not yet life-level association beyond one event. A cross-event lift (pairs never named by one kind) is the next refinement, and a candidate for the placement clean-up's strict signal.

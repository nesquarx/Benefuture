# Weak associations (LI.78): scrutiny of the process

Tool `lifeimage/weak_assoc.py` (`python3 -m lifeimage.weak_assoc`), predictions and outcome of the fix in `weak_assoc_predictions.md`. Kind rates from a 7,000-person world (seed 1), per 1,000 person-years touching any field.

## The six rejected pairs, traced

Every kind line below is a hand-set record in `lifeimage/eventgen/catalog.py` (equal weights over four relations: form, content, outcome, setting).

| Pair (v1 rank) | Kinds naming both | Kinds naming one only | Cause |
|---|---|---|---|
| gambling - sport spectating (21) | `sports_event` (7.5): content `[sport_spectating, socialising, gambling]` | none: gambling exists only in this line | i, iii: a hand-set content line bundles betting with attending a match; one kind, so Dice 1 |
| arts and humanities studies - history and archaeology (26) | `cultural_site_visit` (9.5): content `[cultural_visits, history_science, tourism_travel]`, outcome `[cultural_visits, arts_humanities_studies]` | none | i, iii: a museum visit is coded as research fields; they are the research disciplines, not the visit |
| home utilities and energy - emergency services (30) | `burglary_victim` (1.2): content names `home_energy_utilities`, setting names `public_safety_emergency` | emergency: assault, robbery, sexual violence, theft victims, infectious illness | i, iii and rarity: home energy is named by this single kind (wrong pick for a burglary), so its support sits inside one bundle; lift 101 is the rare field's, Dice 0.24 |
| construction trades, manufacturing, occupational safety - skilled trades (27-29) | `industry_work_start` (5.5): content `[manufacturing, construction_trades, skilled_trades, employment_job, occupational_safety]` | skilled trades also in `vocational_training_start` (3.8) | i, iii, and ii for construction - skilled trades: the same industry-work line bundles five trade and safety fields; construction trades and skilled trades share the ISCO group 7 anchor and overlap in content (carpenters, electricians versus wood and repair trades) |

None is a chance pair (supports 2,019 to 14,266). The mechanism is the same for all: a pair counted once per person-year however it arises, so a bundle named by one event is read as a life-level association.

## The top 100 by cause (v1 top lift, containment of the rarer field in kinds naming both at least 0.8)

| Cause | Top 30 | Top 100 |
|---|---|---|
| i hand-set kind bundling unrelated or loosely related fields | 29 | 91 |
| ii near-duplicate fields (specific shared anchor, or label or description words overlap) | 1 | 2 |
| iii within-event co-membership counted as life-level association | all of i and ii (30) | 93 |
| iv chance at low support (under 10 person-years) | 0 | 0 |
| v other: pairs also made by different events | 0 | 7 |

Reading: 93% of the top 100 is within-event; the fields are bundled by the generator's own lines, so the list shows what the 4-membership kind lines contain. Chance at low support is not what the author saw. Near-duplicate fields matter mostly as the reason a kind bundles them (skilled trades).

## Fix built: cross-event support (`basis="cross"`)

A pair counts in a person-year only when different events touch its two fields. Effect measured at 70,000 people (`weak_assoc_predictions.md`): none of the six pairs remains in the top 30 (cross lift 0.99, 1.13, 1.86, and no cross support for the skilled trades), hand bundles fall from 91 to 8 of the top 100, pair coverage at support 3 moves from 40.6% to 40.4%. The report's `top_lift` is now cross-event; `top_lift_any` keeps the old ranking.

Limits, found by the same measurement: (a) a kind repeated inside one year leaks a bundle (81 and 151 person-years for two of the rejected pairs, lift near 1, so harmless for ranking); (b) the new top 30 is led by two other generator structures: annual survey-reference kinds drawn in the same sampled occasion years (13 of 30), and the offence-to-conviction chain with its own hand-set lines. A claim that cross-event lift is a life-level association is therefore not supported yet.

## Built fixes (2026-12-03, `cooccurrence.py`)

1. **Occasion-year conditioning (`condition_occasion=True`):** Annual-dominant fields (`domains.ANNUAL`, `voting`, `religious_service`) are conditioned on the `n_occ_py` occasion person-years (`23,264` of `304,696` in the 14,000-person run), cutting annual-pair share in cross-event top-30 lift from `25/30` to `0/30`. (Toy assumption of `domains._annual` noted in `README.md`.)
2. **Cross-basis shuffled-null check (`shuffled_null_cross`):** Slot-preserving year shuffles (`20` reps) measure `p99 = 11.34` (max `21.51`) at support `3–4`, `5.81` at `5–9`, `3.87` at `10–19`, and `4.14` at `20+`: raising `min_support` cuts the `3–4` rare-pair spike (e.g. `c.cybercrime - c.gambling` at support `3`), though unequal marginal frequencies leave `p99 > 2.0` even at `20+` without an expected-count or z-score floor.
3. **LI.79 Step 1 windowed directed temporal lift (`directed_lift`, `w = 5` years):** Forward-window (`0 < t_b - t_a <= w`) directed lift and asymmetry cleanly separate forward causal chains (`c.birth_of_child -> c.public_health_science` lift `127.52`, asym `0.996`; `c.drug_crime -> c.rites_of_passage` lift `70.75`, asym `0.811`) from recurring symmetric states (`c.counselling_therapy <-> c.domestic_abuse` asym `0.500`) and ignore simultaneous bundles.

## Still proposed, not built

1. Kind memberships taken from the tuned extractor (v7 blind labels mapped to domains) instead of hand-set lines, once the label-mapping pass lands; until then every membership line is a hypothesis. Candidate line edits for the author, never applied here: `sports_event` content drops `c.gambling`; `cultural_site_visit` drops the two research fields; `burglary_victim` drops `c.home_energy_utilities`; split `industry_work_start`'s content by trade.
2. An expected-count or z-score floor alongside `cooccurrence.min_support` so rare cross-pairs (e.g. support 3 mixed annual/non-annual pairs) do not enter top lift.

## Coarse field pairs that look like duplicates (for the author; nothing merged)

Evidence is weak by itself: shared anchors are broad (an ISIC section, an OpenAlex field), and `duplicate_candidates()` lists 53. Most plausible by wording and role: counselling and therapy with therapy and social work (label overlap 0.67); bullying and harassment with online harassment; teaching profession with tutoring and teaching; construction and building trades with craft and skilled trades (also with civil engineering); agriculture, forestry and fishing work with horticulture and farming (kind overlap 0.77); public transport with transport and logistics work (and air travel); ecology science with wildlife conservation and environmental stewardship; mental health with psychology; medicine science with public health science and physical health; artificial intelligence and machine learning with computer science; mathematics with statistics and data; business administration, customer service and employment and job (anchor ISCO 4). The cybercrime clique (cybercrime, cybersecurity, online harassment, stalking and privacy) is a bundle of one kind line, not an overlap of definitions.

## From co-occurrence to typed, directed relations (LI.79)

Co-occurrence is symmetric evidence; domain associations are causal relations to be treated as such eventually (prerequisite, enables, causes, part-of). Path, not built here:

1. Temporal order from generator lives: for an ordered pair (a, b), the share of person-years or person-windows in which an event touching a precedes one touching b within a window w, against b's base rate in windows with no preceding a (a directed lift). `Counts.before` already counts, per person-year, strictly earlier events (valid time), so a windowed or cross-year version is a small extension; the counts keep event order and time inside the person-year, and the report carries `before_ab` and `before_ba` per pair as evidence (not used by any layout).
2. Extracted layer-D `causes`, `part_of` and `enables` links from mapped real events, lifted from event pairs to domain pairs the way event co-occurrence is rolled up; typed edges need a type per link, which the generator produces only for a few chains (level completed then next started, marriage then first birth).
3. Typing: a before-bias with a stable gap and a necessity pattern (b rarely without a) reads prerequisite; a before-bias without necessity reads enables; a linked cause reads causes; containment of intervals reads part-of.

Cautions: common causes (age and life stage make unrelated domains follow one another); selection (only recorded events, and the generator draws the annual kinds in shared occasion years, so order inside them is arbitrary); generator bundling (a hand-set line puts two fields in one event, so no order exists inside it and a repeated bundle fakes one); a symmetric pair with equal `before_ab` and `before_ba`, as the rejected pairs show (80 and 80, 151 and 151), carries no direction; the generator can only confirm order it was built to produce, so the directed estimate is a test of the pipeline, and only real extracted links bear on the world.
